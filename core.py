"""Offline audio pipeline. No network clients are used at runtime."""
from __future__ import annotations

import collections
import dataclasses
import json
import math
import os
import re
import sys
import threading
import time
import unicodedata
from pathlib import Path
from paths import HOME_DIR
from meeting_language import (LINGERING_CONNECTOR, can_join_caption, clean_recognized_segment, join_caption,
                              name_pattern, normalize_recognized_names,
                              prefer_neutral_address, prepare_meeting_english, prepare_written_vietnamese,
                              protected_names, recognized_name_matches, refine_meeting_vietnamese,
                              refine_written_english, speech_hotwords, translation_terms)

os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'

import numpy as np
import ctranslate2  # Load the current C++ runtime before Qt's bundled legacy runtime.
from scipy.signal import resample_poly

RATE = 16000
ROOT = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent


def model_directory(name):
    bundled = ROOT / 'models' / name
    return bundled if (bundled / 'model.bin').is_file() else HOME_DIR / 'models' / name


@dataclasses.dataclass
class Caption:
    id: int
    source: str
    translation: str
    final: bool
    elapsed: float
    processing: float
    age: float
    uncertain: bool = False


class AudioBuffer:
    """Bound incoming sound by duration; make every discontinuity visible."""
    def __init__(self, max_seconds=10.0):
        self.max_samples = int(max_seconds * RATE)
        self.parts = collections.deque()
        self.samples = 0
        self.dropped = 0
        self.closed = False
        self.cv = threading.Condition()

    def put(self, audio, captured_at=None):
        with self.cv:
            if self.closed:
                return
            self.parts.append((audio, captured_at or time.monotonic()))
            self.samples += len(audio)
            while self.samples > self.max_samples and self.parts:
                old, _ = self.parts.popleft()
                self.samples -= len(old)
                self.dropped += len(old)
            self.cv.notify()

    def get(self):
        with self.cv:
            self.cv.wait_for(lambda: self.parts or self.closed, timeout=0.2)
            dropped, self.dropped = self.dropped, 0
            if self.parts:
                audio, stamp = self.parts.popleft()
                self.samples -= len(audio)
                return audio, stamp, dropped
            return None, 0, dropped

    def close(self):
        with self.cv:
            self.closed = True
            self.cv.notify_all()

    @property
    def seconds(self):
        with self.cv:
            return self.samples / RATE


def devices():
    import pyaudiowpatch as pa
    with pa.PyAudio() as p:
        result = [dict(d) for d in p.get_loopback_device_info_generator()]
        try:
            default = p.get_default_wasapi_loopback()['index']
        except (OSError, ValueError):
            default = -1
    return result, default


class Loopback:
    def __init__(self, device_index, sink, meter, on_error):
        self.device_index, self.sink = device_index, sink
        self.meter, self.on_error = meter, on_error
        self.stop_event = threading.Event()
        self.thread = None

    def start(self):
        self.thread = threading.Thread(target=self._run, name='WindowsLoopback', daemon=True)
        self.thread.start()

    def _run(self):
        import pyaudiowpatch as pa
        import ctypes
        com_result = ctypes.windll.ole32.CoInitializeEx(None, 0)
        try:
            with pa.PyAudio() as p:
                d = p.get_device_info_by_index(self.device_index)
                rate, channels = int(d['defaultSampleRate']), int(d['maxInputChannels'])
                n = int(rate * 0.03)
                divisor = math.gcd(rate, RATE)
                pending_native = np.empty(0, np.float32)

                def callback(data, frames, info, status):
                    nonlocal pending_native
                    if self.stop_event.is_set():
                        return None, pa.paComplete
                    try:
                        if status & pa.paInputOverflow:
                            self.on_error('Thiết bị âm thanh bị tràn bộ đệm; có thể mất một đoạn tiếng')
                        a = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768
                        a = a.reshape(-1, channels).mean(axis=1)
                        self.meter(float(np.sqrt(np.mean(a * a) + 1e-12)))
                        pending_native = np.concatenate([pending_native, a])
                        while len(pending_native) >= n:
                            block, pending_native = pending_native[:n], pending_native[n:]
                            if rate != RATE:
                                block = resample_poly(block, RATE // divisor, rate // divisor).astype(np.float32)
                            self.sink.put(block, time.monotonic() - len(pending_native)/rate)
                    except Exception:
                        self.on_error('Không thể đọc âm thanh từ thiết bị đã chọn')
                        self.stop_event.set()
                        return None, pa.paAbort
                    return None, pa.paContinue

                with p.open(format=pa.paInt16, channels=channels, rate=rate, input=True,
                            input_device_index=self.device_index, frames_per_buffer=512,
                            stream_callback=callback) as stream:
                    while not self.stop_event.wait(0.1):
                        if not stream.is_active():
                            raise RuntimeError('Thiết bị đã ngắt kết nối. Chọn lại thiết bị và bắt đầu lại.')
        except Exception as e:
            if not self.stop_event.is_set():
                self.on_error(str(e))
                self.stop_event.set()
        finally:
            if com_result in (0, 1):
                ctypes.windll.ole32.CoUninitialize()

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=3)


class VoiceDetector:
    """Stateful Silero VAD on 32 ms frames, pinned to faster-whisper 1.2.1."""
    def __init__(self):
        from faster_whisper.vad import get_vad_model
        self.session = get_vad_model().session
        self.reset()

    def reset(self):
        self.h = np.zeros((1, 1, 128), dtype=np.float32)
        self.c = np.zeros_like(self.h)
        self.context = np.zeros(64, dtype=np.float32)

    def __call__(self, frame):
        inp = np.concatenate([self.context, frame])[None, :]
        prob, self.h, self.c = self.session.run(None, {'input': inp, 'h': self.h, 'c': self.c})
        self.context = frame[-64:].copy()
        return float(np.asarray(prob).ravel()[-1])


def split_sentences(text):
    abbreviations = {'mr.', 'mrs.', 'ms.', 'dr.', 'prof.', 'sr.', 'jr.', 'vs.',
                     'etc.', 'e.g.', 'i.e.', 'u.s.', 'u.k.', 'inc.', 'ltd.'}
    pieces = re.split(r'(?<=[.!?])\s+', text.strip())
    result = []
    for part in pieces:
        if not part:
            continue
        previous_word = result[-1].split()[-1] if result else ''
        if result and (previous_word.lower() in abbreviations or re.fullmatch(r'[A-Z]\.', previous_word)):
            result[-1] += ' ' + part
        else:
            result.append(part)
    return result


class TextTranslator:
    def __init__(self, direction):
        import sentencepiece as spm
        model = model_directory(direction)
        if not (model / 'model.bin').is_file():
            raise RuntimeError(f'Thiếu mô hình {direction} trong thư mục models của ClearBridge.')
        self.engine = ctranslate2.Translator(str(model), device='cpu', compute_type='int8',
                                              inter_threads=1, intra_threads=2)
        self.source_sp = spm.SentencePieceProcessor(model_file=str(model / 'source.spm'))
        self.target_sp = spm.SentencePieceProcessor(model_file=str(model / 'target.spm'))
        self.vocab = json.loads((model / 'vocab.json').read_text(encoding='utf-8'))
        self.language_token = ['>>vie<<'] if direction == 'en-vi' else []
        self.cache = collections.OrderedDict()

    def _decode_options(self, text, count):
        pieces = self.language_token + self.source_sp.encode(text, out_type=str) + ['</s>']
        encoded = [token if token in self.vocab else '<unk>' for token in pieces]
        result = self.engine.translate_batch([encoded], beam_size=3 if count == 1 else 5,
                                             num_hypotheses=count, max_input_length=512,
                                             max_decoding_length=384)[0].hypotheses
        decoded = tuple(self.target_sp.decode([x for x in hypothesis if x not in ('</s>', '<pad>', '>>vie<<')]).strip()
                        for hypothesis in result)
        if self.language_token:
            return tuple(prefer_neutral_address(text, translation) for translation in decoded)
        return decoded

    def _sentence_options(self, text, names, count):
        text = text.strip()
        matches = list(recognized_name_matches(text, names) if self.language_token else name_pattern(names).finditer(text))
        if not matches:
            return self._decode_options(text, count)
        canonical = {name.casefold(): name for name in names}
        # Familiar personal names survive this model's translation more reliably
        # than arbitrary sentinel tokens. Restore the exact configured spelling.
        aliases = [name for name in ('Mary', 'John', 'Anna', 'Robert', 'David', 'Peter', 'Linda', 'Paul')
                   if not name_pattern((name,)).search(text)]
        if len(matches) <= len(aliases):
            parts, replacements, end = [], {}, 0
            for match, alias in zip(matches, aliases):
                parts.extend((text[end:match.start()], alias))
                replacements[alias] = canonical[match[0].casefold()]
                end = match.end()
            options = self._decode_options(''.join(parts) + text[end:], count)
            aliases_in_output = name_pattern(tuple(replacements))
            restored = tuple(aliases_in_output.sub(lambda m: replacements[m[0].title()], translated)
                             for translated in options
                             if all(len(name_pattern((alias,)).findall(translated)) == 1 for alias in replacements))
            if restored:
                return restored

        # If decoding omits a name, translate around it so the name never
        # disappears or turns into a pronoun. Keep punctuation in place.
        parts, end = [], 0
        for match in matches:
            parts.extend((self._fragment(text[end:match.start()]), canonical[match[0].casefold()]))
            end = match.end()
        parts.append(self._fragment(text[end:]))
        return (re.sub(r'\s+([,.;?!:])', r'\1', ' '.join(part for part in parts if part)),)

    def _fragment(self, text):
        text = text.strip()
        return self._decode_options(text, 1)[0] if any(c.isalnum() for c in text) else text

    def translate(self, text, names=()):
        text = unicodedata.normalize('NFC', text)
        key = (text, names)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        translated = '\n'.join(' '.join(self._sentence_options(part, names, 1)[0]
                               for sentence in split_sentences(line)
                               for part in re.findall(r'.{1,280}(?:\s+|$)|\S+', sentence))
                               for line in text.strip().splitlines())
        self.cache[key] = translated
        if len(self.cache) > 128:
            self.cache.popitem(last=False)
        return translated

    def translate_written(self, text, names):
        prepared = prepare_written_vietnamese(unicodedata.normalize('NFC', text))
        names = translation_terms(prepared, names)
        if '\n' in prepared or len(prepared) > 240 or len(split_sentences(prepared)) != 1:
            return self.translate(prepared, names), ()
        time_prefix = ''
        match = re.match(r'^(hôm nay|hôm qua|ngày mai)[, ]+(?=(?:tôi|chúng tôi|mình|chúng ta|bạn)\b)',
                         prepared, re.I)
        if match:
            time_prefix = {'hôm nay': 'Today', 'hôm qua': 'Yesterday', 'ngày mai': 'Tomorrow'}[match[1].casefold()]
            prepared = prepared[match.end():]
        choices = tuple(refine_written_english(prepared, choice)
                        for choice in self._sentence_options(prepared, names, 4))
        if time_prefix:
            choices = tuple(f'{time_prefix}, ' + re.sub(r'^(We|You|They|He|She|It|The)\b',
                            lambda m: m[0].lower(), choice) for choice in choices if choice)
        distinct = tuple(dict.fromkeys(choice for choice in choices if choice))
        if distinct:
            numbers = re.findall(r'\d+', distinct[0])
            negative = re.compile(r"\b(?:not|never|no)\b|n['’]t\b", re.I)
            distinct = (distinct[0], *(choice for choice in distinct[1:] if re.findall(r'\d+', choice) == numbers
                                        and bool(negative.search(choice)) == bool(negative.search(distinct[0]))))
        return (distinct[0], distinct[1:]) if distinct else ('', ())


@dataclasses.dataclass(frozen=True)
class SpeechResult:
    text: str
    score: float
    needs_review: bool
    repaired_loop: bool


class LocalModels:
    def __init__(self, status=lambda _: None, quality='fast'):
        self.quality = quality
        asr_dir = 'asr-base' if quality == 'fast' else 'asr-small'
        for d in [asr_dir, 'en-vi']:
            if not (model_directory(d) / 'model.bin').is_file():
                raise RuntimeError(f'Thiếu mô hình {d}. Giữ thư mục models cạnh ClearBridge.exe.')
        status('Đang nạp nhận dạng tiếng Anh trên CPU…')
        self.asr = self._load_recognizer(model_directory(asr_dir))
        small = model_directory('asr-small')
        self.recovery_model_path = small if quality == 'fast' and (small / 'model.bin').is_file() else None
        self.recovery_model = None
        status('Đang nạp bộ dịch Anh → Việt…')
        self.text_model = TextTranslator('en-vi')
        self.cache = self.text_model.cache

    @staticmethod
    def _load_recognizer(path):
        from faster_whisper import WhisperModel
        return WhisperModel(str(path), device='cpu', compute_type='int8', cpu_threads=4,
                            num_workers=1, local_files_only=True)

    def recognize(self, audio, prompt='', names=(), *, final=False, retry=True):
        primary = self._speech_pass(audio, speech_hotwords(prompt, names, final=final, include_names=final), names)
        result = primary
        if final and retry and (not primary.text or primary.needs_review or primary.repaired_loop
                                or not can_join_caption(primary.text) and primary.text.endswith(('...', '…'))):
            # A second reading is bounded to one pass, and has no name bias.
            alternate = self._speech_pass(audio, speech_hotwords(prompt, names, final=True), names, recovery=True)
            minimum = primary.score - 0.12 if primary.repaired_loop else primary.score + 0.05
            if (alternate.text and not alternate.needs_review and not alternate.repaired_loop
                    and (not primary.text or alternate.score >= minimum)):
                result = alternate
        incomplete = final and result.text.endswith(('...', '…'))
        return result.text, bool(result.text and (result.needs_review or result.repaired_loop or incomplete))

    def _speech_pass(self, audio, hotwords, names, *, recovery=False):
        # On six to eight seconds of audio, hundreds of generated tokens are usually a decoder loop.
        seconds = len(audio) / RATE if audio is not None else 0
        recognizer = self.asr
        if recovery and getattr(self, 'recovery_model_path', None):
            if self.recovery_model is None:
                self.recovery_model = self._load_recognizer(self.recovery_model_path)
            recognizer = self.recovery_model
        segments, _ = recognizer.transcribe(
            audio, language='en', task='transcribe', beam_size=3 if recovery else 1, best_of=1,
            temperature=0, condition_on_previous_text=False, vad_filter=False,
            hotwords=hotwords, word_timestamps=False,
            max_new_tokens=max(24, min(128, math.ceil(seconds * 12) + 12)),
            repetition_penalty=1.06 if recovery else 1.03, no_repeat_ngram_size=5 if recovery else 0,
            no_speech_threshold=0.6, log_prob_threshold=-1.0,
            compression_ratio_threshold=2.4, suppress_blank=True)
        items = []
        repaired_loop = False
        known_name = name_pattern(names) if names else None
        for segment in segments:
            raw = segment.text.strip()
            text = clean_recognized_segment(raw)
            repaired_loop |= text != raw and len(raw.split()) >= 4
            if not text or re.fullmatch(r'(?:and|or|but|the)[ .…]*', text, re.I):
                continue
            isolated_name = known_name and known_name.fullmatch(text.strip(' ,.!?…'))
            if isolated_name and segment.avg_logprob < -0.7 and segment.no_speech_prob >= 0.45:
                continue
            items.append((text, segment.avg_logprob, bool(isolated_name and segment.no_speech_prob >= 0.45)))
        combined = ' '.join(text for text, _, _ in items)
        text = clean_recognized_segment(combined)
        repaired_loop |= text != combined
        if not text:
            return SpeechResult('', -math.inf, True, repaired_loop)
        score = sum(score for _, score, _ in items) / len(items)
        return SpeechResult(normalize_recognized_names(text, names), score,
                            score < -0.7 or any(weak for _, _, weak in items), repaired_loop)

    def translate(self, text, names=(), recent=()):
        prepared = prepare_meeting_english(text, recent)
        result = self.text_model.translate(prepared, translation_terms(prepared, names))
        return refine_meeting_vietnamese(prepared, result, recent)


def strip_overlap(previous, current):
    a, b = previous.split(), current.split()
    clean = lambda x: re.sub(r'[^\w]', '', x).casefold()
    for n in range(min(12, len(a), len(b)), 0, -1):
        if [clean(x) for x in a[-n:]] == [clean(x) for x in b[:n]]:
            return ' '.join(b[n:])
    return current


class Pipeline:
    """One bounded utterance; interim hypotheses replace the same caption."""
    def __init__(self, models, sink, on_caption, status, meter=lambda _: None,
                 hints='', quiet=True, fast=True, names=''):
        self.models, self.sink, self.on_caption = models, sink, on_caption
        self.status, self.meter, self.hints = status, meter, hints
        self.quiet, self.fast = quiet, fast
        self.names = protected_names(names)
        self.recent = collections.deque(maxlen=5)
        self.stop_event = threading.Event()
        self.vad = VoiceDetector()
        self.id = 0
        self.previous = ''
        self.start_time = time.monotonic()
        # Include speech just below the VAD threshold before the first voiced frame.
        self.pre = collections.deque(maxlen=18 if quiet else 7)
        self.frames = []
        self.pending = np.empty(0, np.float32)
        self.silence = self.spoken = self.since_decode = 0
        self.last_source = ''
        self.gain = 1.0
        self.overlap = False
        self.latest_stamp = self.start_time
        self.utterance_elapsed = 0.0
        self.caption_tail = None

    def reset_utterance(self):
        self.frames = []
        self.silence = self.spoken = self.since_decode = 0
        self.last_source = ''
        self.overlap = False

    def _decode(self, final=False):
        minimum_voiced = 3 if final and self.quiet else 5
        if not self.frames or self.spoken < minimum_voiced:
            return
        t = time.monotonic()
        audio = np.concatenate(self.frames)
        text, uncertain = self.models.recognize(audio, self.hints, self.names, final=final,
                                                retry=final and self.sink.seconds < 0.65)
        if self.overlap:
            text = strip_overlap(self.previous, text)
        if not text:
            # An interim is provisional: explicitly clear it if the final is empty.
            if final and self.last_source:
                self.on_caption(Caption(self.id, '', '', True, self.utterance_elapsed,
                                        time.monotonic()-t, 0, True))
            return
        if text == self.last_source and not final:
            return
        caption_id, elapsed = self.id, self.utterance_elapsed
        if final:
            self.previous = text
            if self.caption_tail:
                earlier, deadline = self.caption_tail
                joined = join_caption(earlier.source, text) if elapsed <= deadline else ''
                if joined:
                    if self.last_source:
                        self.on_caption(Caption(self.id, '', '', True, elapsed, 0, 0, True))
                    caption_id, elapsed, text = earlier.id, earlier.elapsed, joined
                    uncertain = earlier.uncertain or uncertain
                    self.caption_tail = None
                else:
                    self._flush_caption_tail()
        translated = self.models.translate(text, self.names, self.recent)
        self.last_source = text
        caption = Caption(caption_id, text, translated, final, elapsed, time.monotonic()-t,
                          max(0, time.monotonic()-self.latest_stamp), uncertain)
        if final and can_join_caption(text):
            self.caption_tail = (caption, self.latest_stamp - self.start_time + 1.1)
            self.on_caption(dataclasses.replace(caption, final=False))
            return
        self.on_caption(caption)
        if final:
            if not uncertain:
                self.recent.append(text)

    def _flush_caption_tail(self):
        if self.caption_tail:
            caption, _ = self.caption_tail
            self.caption_tail = None
            self.on_caption(caption)
            if not caption.uncertain:
                self.recent.append(caption.source)

    def feed(self, audio, stamp):
        self.pending = np.concatenate([self.pending, audio])
        while len(self.pending) >= 512 and not self.stop_event.is_set():
            frame, self.pending = self.pending[:512].copy(), self.pending[512:]
            self.latest_stamp = stamp - len(self.pending) / RATE
            rms = float(np.sqrt(np.mean(frame * frame) + 1e-12))
            target = min(8.0 if self.quiet else 3.0, 0.06 / max(rms, 0.001))
            self.gain = 0.85 * self.gain + 0.15 * target
            frame = np.clip(frame * self.gain, -1, 1).astype(np.float32)
            voice = self.vad(frame) > (0.27 if self.quiet else 0.45)
            if not self.frames:
                if self.caption_tail and self.latest_stamp - self.start_time > self.caption_tail[1]:
                    self._flush_caption_tail()
                self.pre.append(frame)
                if voice:
                    self.id += 1
                    self.utterance_elapsed = max(0, self.latest_stamp-self.start_time)
                    self.frames = list(self.pre)
                    self.pre.clear()
                    self.spoken = 1
            else:
                self.frames.append(frame)
                self.spoken += int(voice)
                self.silence = 0 if voice else self.silence + 1
                self.since_decode += 1
                max_frames = 188 if self.fast else 250  # 6 or 8 seconds, always bounded.
                pause_frames = 25 if LINGERING_CONNECTOR.search(self.last_source) else 17
                if self.silence >= pause_frames or len(self.frames) >= max_frames:
                    hard_cut = self.silence < pause_frames
                    self._decode(final=True)
                    tail = self.frames[-18:] if hard_cut else []
                    self.reset_utterance()
                    if tail:
                        self.id += 1
                        self.frames = tail
                        self.overlap = True
                        self.utterance_elapsed = max(0, self.latest_stamp-self.start_time)
                elif (self.fast and self.since_decode >= 32 and self.spoken >= 15
                      and self.sink.seconds < 0.5):
                    self._decode()
                    self.since_decode = 0

    def run(self):
        while not self.stop_event.is_set():
            audio, stamp, lost = self.sink.get()
            if lost:
                # Close the old row before declaring the gap; do not join unrelated speech.
                self._flush_caption_tail()
                self._decode(final=True)
                self._flush_caption_tail()
                self.reset_utterance()
                self.pending = np.empty(0, np.float32)
                self.pre.clear()
                self.vad.reset()
                self.status(f'Quá tải: bỏ lỡ {lost/RATE:.1f} giây âm thanh. Đóng bớt ứng dụng nặng rồi thử chế độ Nhanh.')
            if audio is not None:
                self.feed(audio, stamp)
            elif self.frames and time.monotonic() - self.latest_stamp > 0.5:
                # WASAPI can stop emitting packets when nothing plays. Finish the
                # last phrase without waiting for another application to make sound.
                self.feed(np.zeros(8192, np.float32), time.monotonic())
            elif self.caption_tail and time.monotonic() - self.start_time > self.caption_tail[1]:
                self._flush_caption_tail()
            if self.sink.closed and audio is None:
                break
        self._decode(final=True)
        self._flush_caption_tail()

    def stop(self):
        self.stop_event.set()
        self.sink.close()

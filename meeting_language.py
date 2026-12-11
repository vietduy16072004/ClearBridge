"""Small, local language rules for names, meeting idioms and reply suggestions."""
import re
import unicodedata
from collections import Counter
from itertools import chain


def protected_names(raw=''):
    entries = (unicodedata.normalize('NFC', part.strip()) for part in re.split(r'[,;\n]', raw))
    names = {}
    for name in entries:
        if name and len(name) <= 60:
            names.setdefault(name.casefold(), name)
    return tuple(names.values())[:20]


def name_pattern(names):
    if not names:
        return re.compile(r'(?!)')
    return re.compile(r'(?<!\w)(?:' + '|'.join(re.escape(n) for n in sorted(names, key=len, reverse=True))
                      + r')(?!\w)', re.I)


ARTICLE_NOUN = re.compile(r'\s+(?:e-?mail|issue|error|update|example|item|invoice|appointment|'
                          r'opportunity|option|answer|account|idea|estimate|owner|organization)\b', re.I)


def recognized_name_matches(text, names):
    for match in name_pattern(names).finditer(text):
        if match[0].casefold() == 'an' and ARTICLE_NOUN.match(text, match.end()):
            continue
        yield match


def normalize_recognized_names(text, names):
    if not names:
        return text
    canonical = {name.casefold(): name for name in names}
    if 'duy' in canonical:
        # English decoders can spell this sound like an English name. Require
        # a clear direct address, and respect separately configured names.
        alternatives = tuple(name for name in ('Dewey', 'Duey', 'Dwee') if name.casefold() not in canonical)
        if alternatives:
            spellings = '|'.join(alternatives)
            text = re.sub(r'(^|[,.!?]\s+|\b(?:hey|hi|hello|thanks|thank you)\s+)(?:' + spellings +
                          r')(?=\s*(?:[,.:!?]|$)|\s+(?:can|could|would|will|did|do|are|have) you\b)',
                          lambda match: match[1] + canonical['duy'], text, flags=re.I)
    parts, end = [], 0
    for match in recognized_name_matches(text, names):
        parts.extend((text[end:match.start()], canonical[match[0].casefold()]))
        end = match.end()
    return ''.join((*parts, text[end:]))


def speech_hotwords(hints, names):
    # Names are for spelling and translation, not acoustic prompts.
    if names:
        hints = name_pattern(names).sub('', hints)
    terms = (term.strip() for term in re.split(r'[,;\n]', hints))
    return ', '.join(filter(None, terms))[:350] or None


SPEECH_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
FILLER = re.compile(r'(?:u+h+|u+h*m+|e+r+m+|h+m+|m+|a+h+|e+h+|ờ+|ừ+m*)', re.I)
STRETCHED_LETTER = re.compile(r'([^\W\d_])\1{2,}')
LIST_SEPARATOR = re.compile(r'\s*[,;]+\s*')


def repeated_list_spans(text, tokens, words):
    start = 0
    for end in range(1, len(tokens) + 1):
        if end < len(tokens) and LIST_SEPARATOR.fullmatch(text[tokens[end - 1].end():tokens[end].start()]):
            continue
        length = end - start
        if length >= 8:
            counts = Counter(words[start:end])
            repeated = sum(count for count in counts.values() if count >= 2)
            if len(counts) <= length // 3 and repeated >= length * 0.8:
                yield start, end
        start = end


def decoder_loop_spans(words):
    index = 0
    while index < len(words):
        for width in (1, 2, 3):
            pattern = words[index:index + width]
            if words[index:index + 4 * width] != pattern * 4:
                continue
            end = index + 4 * width
            while words[end:end + width] == pattern:
                end += width
            # Whisper can stop mid-word at the end of a loop.
            if end == len(words) - 1 and pattern[0].startswith(words[end]):
                end += 1
            yield index, end
            index = end
            break
        else:
            index += 1


def clean_recognized_segment(text):
    """Remove hesitation-only segments and repeated decoder output."""
    tokens = list(SPEECH_WORD.finditer(text))
    words = [token[0].casefold() for token in tokens]
    if not words or all(FILLER.fullmatch(word) for word in words):
        return ''
    folded = [STRETCHED_LETTER.sub(r'\1', word) for word in words]
    spans = sorted(chain(decoder_loop_spans(folded), repeated_list_spans(text, tokens, folded)))
    if not spans:
        return text.strip()

    parts = []
    cut = 0
    for start, end in spans:
        if tokens[start].start() > cut:
            parts.append((text[cut:tokens[start].start()], bool(cut)))
        cut = max(cut, tokens[end - 1].end())
    parts.append((text[cut:], True))
    kept = []
    for fragment, after_loop in parts:
        fragment = fragment.strip(' ,;:\t\n')
        if after_loop:
            fragment = re.sub(r'^[.!?…]+\s+', '', fragment)
        if any(not FILLER.fullmatch(token[0]) for token in SPEECH_WORD.finditer(fragment)):
            kept.append(fragment)
    return ' '.join(kept)


TOPICS = (
    (r'\b(?:deploy(?:ment|ing)?|release|rollout|rollback|production)\b', 'the deployment'),
    (r'\b(?:tests?|test cases?|QA|regression|staging)\b', 'the test results'),
    (r'\b(?:API|endpoint|request|response|server)\b', 'the API behavior'),
    (r'\b(?:logs?|traces?|stack trace|error messages?)\b', 'the logs'),
    (r'\b(?:bugs?|issue|crash|error|reproduc\w*|fails?|failure|broken)\b', 'the reported issue'),
    (r'\b(?:pull request|PR|code review|patch|diff)\b', 'the code changes'),
    (r'\b(?:database|SQL|migration|query|schema)\b', 'the database changes'),
    (r'\b(?:deadline|ETA|schedule|timeline|by Friday|estimate)\b', 'the timeline'),
    (r'\b(?:design|UI|layout|screen|mobile|button)\b', 'the UI behavior'),
)

TECHNICAL_TERMS = ('API', 'QA', 'PR', 'UI', 'UX', 'SQL', 'CI/CD', 'GitHub', 'staging', 'hotfix')

ENGLISH_ROLES = {
    **dict.fromkeys(('you', 'your', 'yours', 'yourself', 'yourselves'), 'bạn'),
    **dict.fromkeys(('he', 'him', 'his', 'himself'), 'anh'),
    **dict.fromkeys(('she', 'her', 'hers', 'herself'), 'cô'),
}
ENGLISH_PRONOUN = name_pattern(tuple(ENGLISH_ROLES))
VIETNAMESE_ROLES = {'anh': 'anh', 'cậu': 'anh', 'cô': 'cô', 'chị': 'cô'}
VIETNAMESE_PRONOUN = re.compile(r'\b(?:(?P<gender>anh|cậu|cô|chị)(?P<qualifier>\s+(?:ấy|ta|đó|kia))?|bạn)\b', re.I)
OTHER_USES = re.compile(
    r'\b(?:anh (?:em|trai|rể|họ|cả|hùng)|cậu (?:bé|chủ|ruột)|chị (?:em|gái|họ|cả)|'
    r'cô (?:giáo|dì|dâu|đơn|lập|đặc|gái|ruột)|'
    r'(?:tiếng|người|nước|vương quốc) Anh)\b', re.I)


def prefer_neutral_address(source, translated):
    """Use bạn for the listener, retaining gendered third-person references."""
    roles = [ENGLISH_ROLES[word] for word in ENGLISH_PRONOUN.findall(source.casefold())]
    has_listener = 'bạn' in roles
    if not has_listener and not re.match(
            r'^\s*(?:please|tell|send|check|look|take|let me know|give|ask|try|keep|remember)\b', source, re.I):
        return translated

    protected = list(OTHER_USES.finditer(translated))
    if re.search(r'\b(?:England|Britain|British|United Kingdom|UK)\b', source, re.I):
        protected.extend(re.finditer(r'\b(?:ở|tại|sang|đến|từ|về) Anh\b', translated))
    references = [match for match in VIETNAMESE_PRONOUN.finditer(translated)
                  if not any(span.start() <= match.start() < span.end() for span in protected)]

    # Bare third-person forms can be disambiguated when all references survive
    # in order. Explicit forms (anh ấy, cô ta) already identify a third person.
    align = len(references) == len(roles) and all(
        (match['gender'] is not None and not match['qualifier'])
        or VIETNAMESE_ROLES.get((match['gender'] or '').casefold(), 'bạn') == role
        for match, role in zip(references, roles))
    replace = []
    for index, match in enumerate(references):
        if match['gender'] is None:
            continue
        gender = VIETNAMESE_ROLES[match['gender'].casefold()]
        if gender in roles and (
                match['qualifier'] or not has_listener
                or (align and roles[index] == gender)):
            continue
        replace.append(match)
    for match in reversed(replace):
        neutral = 'Bạn' if match[0][0].isupper() else 'bạn'
        translated = translated[:match.start()] + neutral + translated[match.end():]
    return translated


def translation_terms(text, names):
    identifiers = re.findall(r'\b[A-Z]{2,10}-\d+\b|`[^`\n]{1,80}`', text)
    terms = dict.fromkeys((*names, *TECHNICAL_TERMS, *identifiers))
    excluded = {name.casefold() for name in names}
    return (*names, *(term for term in terms if term.casefold() not in excluded))


def topic_for(question, recent):
    for turn in (question, *reversed(recent)):
        ticket = re.search(r'\b[A-Z]{2,10}-\d+\b', turn)
        if ticket:
            return ticket[0]
        matches = [(found.start(), topic) for pattern, topic in TOPICS
                   if (found := re.search(pattern, turn, re.I))]
        if matches:
            return min(matches)[1]
    return ''


def prepare_meeting_english(text, recent=()):
    """Resolve common spoken idioms before sentence translation."""
    topic = topic_for(text, recent)
    api = topic == 'the API behavior'
    retry = re.search(r'\b(?:times|again|already|retry|try)\b', text, re.I)
    if (api or retry) and re.search(r'\bhit (?:it|that|this)\b', text, re.I):
        text = re.sub(r"\bI (?:was )?just hit\b", 'I hit', text, flags=re.I)
        text = re.sub(r'\bhit (?:it|that|this)\b', 'called the API' if api else 'tried it', text, flags=re.I)
        text = re.sub(r'\blike (?=(?:one|two|three|four|five|\d+) times\b)', 'about ', text, flags=re.I)
        if api:
            text = re.sub(r"\b(?:we|I) (?:don't|didn't) get it\b", 'we did not get the result', text, flags=re.I)
    substitutions = (
        (r'\bpull requests?\b', 'PR'),
        (r'\bpush (it|this|that) back to\b', r'postpone \1 until'),
        (r'\b(?:circle|loop) back (?:to|on)\b', 'follow up on'),
        (r'\b(?:take|have) a stab at\b', 'try to solve'),
        (r'\bget (?:to )?the bottom of\b', 'identify the cause of'),
        (r'\b(?:get|be) on the same page (?:about|on)\b', 'have the same understanding of'),
        (r'\b(have|get) (this|that|it) in place\b', r'\1 \2 set up'),
        (r"\byou get it(?=\s*,?\s*right\b)", 'you understand'),
        (r'\bopen up ((?:an?|the|this|that) tickets?)\b', r'open \1'),
        (r'\blook into (why|how|whether|what)\b', r'investigate \1'),
        (r'\b(?:edge|corner) cases?\b', lambda m: 'unusual scenarios' if m[0].endswith('s') else 'unusual scenario'),
        (r'\bwhat(?:’|\x27)s blocking\b', 'what is preventing'),
    )
    for pattern, rewrite in substitutions:
        text = re.sub(pattern, rewrite, text, flags=re.I)
    return text


def prepare_written_vietnamese(text):
    text = re.sub(r'\bbản sửa lỗi\b', 'bản vá phần mềm', text, flags=re.I)
    text = re.sub(r'\bsửa lỗi (?:phần )?giao diện\b', 'sửa các lỗi của giao diện', text, flags=re.I)
    return re.sub(r'\b(?:đẩy|push) (bản vá phần mềm) lên (?:môi trường )?(staging|production)\b',
                  r'triển khai \1 lên môi trường \2', text, flags=re.I)


def refine_written_english(source, result):
    if re.search(r'\bbáo lại\s+(?:sau|vào)\b', source, re.I):
        result = re.sub(r'\breport it(?: back)?\b', 'report back', result, flags=re.I)
    if re.search(r'\btriển khai bản vá phần mềm lên môi trường (?:staging|production)\b', source, re.I):
        result = re.sub(r'\bdeveloped(?= (?:an? |the )?(?:software )?patch)', 'deployed', result, flags=re.I)
        result = re.sub(r'\bpatching\b', 'patch', result, flags=re.I)
        result = re.sub(r"\b(?:on|in) (staging|production)['’]s environment\b", r'to the \1 environment',
                        result, flags=re.I)
        if result.startswith(("I've deployed ", 'I have deployed ')):
            result = re.sub(r'\band waiting\b', "and I'm waiting", result, flags=re.I)
    return result


def refine_meeting_vietnamese(source, result, recent=()):
    if re.search(r'\bAPI requests?\b', source):
        result = re.sub(r'\bAPI yêu cầu\b', 'yêu cầu API', result, flags=re.I)
    if re.search(r'\b(?:software |project )?requirements\b', source, re.I):
        result = re.sub(r'\bđòi hỏi\b', 'yêu cầu', result, flags=re.I)
    if re.search(r'\bworkflows?\b', source, re.I):
        result = re.sub(r'\b(?:dòng chảy|dòng|luồng|nguồn) công việc\b', 'quy trình làm việc', result, flags=re.I)
    ticket_context = re.search(r'\b(?:backlog|kanban|workflow|work item|assign(?:ed|ing|ment)?|bug|tickets?\s+[A-Z]+-\d+)\b',
                               ' '.join((source, *recent)), re.I) or re.search(
        r'\b(?:open(?: up)?|close|assign|file|reopen|review|update)\s+(?:(?:an?|the|this|that)\s+)?tickets?\b',
        ' '.join((source, *recent)), re.I)
    if ticket_context and re.search(r'\b(?:tickets?|owner|originator|complete)\b', source, re.I):
        if (re.search(r'\btickets?\b', source, re.I)
                and not re.search(r'\b(?:flight|plane|train|concert|cinema|bus|fare|admission)\b', source, re.I)):
            result = re.sub(r'\bvé\b', 'ticket', result, flags=re.I)
        if re.search(r'\bowner\b', source, re.I):
            result = re.sub(r'\b[Cc]hủ nhân\b',
                            lambda m: 'Người phụ trách' if m[0][0].isupper() else 'người phụ trách', result)
    if re.fullmatch(r'owner[.!]?', source.strip(), re.I) and re.fullmatch(
            r'(?:chủ nhân|sở hữu|chủ sở hữu)[.!]?', result.strip(), re.I):
        return 'Người phụ trách' + ('.' if source.rstrip().endswith('.') else '')
    if (re.fullmatch(r'complete[.!]?', source.strip(), re.I)
            or (ticket_context and re.search(r'\bcomplete(?=[,.!?]|$)|\b(?:to|as) complete\b', source, re.I))):
        result = re.sub(r'\bhoàn (?:toàn|hảo)\b',
                        lambda m: 'Hoàn tất' if m[0][0].isupper() else 'hoàn tất', result, flags=re.I)
    return result


STATUS_REPLIES = (
    (r'(?:describ(?:e|ed)|explain(?:ed)?)',
     "I've described what I observed.", "I'll describe what I observed and share the key details."),
    (r'document(?:ed)?',
     "I've documented it.", "I'll write it up and share the notes."),
    (r'(?:check(?:ed)?|review(?:ed)?|verif(?:y|ied))',
     "I've checked it.", "I'll check it and share what I find."),
    (r'test(?:ed)?',
     "I've tested it.", "I'll test it and share the results."),
    (r'(?:fix(?:ed)?|resolv(?:e|ed))',
     "I've fixed it.", "I'll look into it and share an update once I've verified the fix."),
    (r'(?:finish(?:ed)?|complet(?:e|ed))',
     "I've finished it.", "I'll share an update on what's still open."),
)


def reply_options(source, recent=(), uncertain=False):
    question = source.strip()
    if not question:
        return ()
    interrogative = re.search(
        r"(?:^|[.!]\s+)(?:(?:so|and|hey|okay|ok|right)[, ]+)?"
        r"(?:[A-Z][\w-]*,\s+)?(?:how|what|why|when|where|who|which|"
        r"(?:can|could|would|will|should|do|did|does|are|is|have|has)\s+(?:you|we|it|they|this|that|there))\b",
        question, re.I)
    if not ('?' in question or interrogative) or len(question.split()) < 2:
        return ()
    if uncertain:
        return (('Hỏi lại', 'Sorry, could you repeat the question? I want to make sure I understood it.'),)
    lower = question.casefold()
    topic = topic_for(question, recent)
    subject = topic or 'this'
    for action, done, pending in STATUS_REPLIES:
        if re.search(r'\b(?:have|did) you\s+(?:(?:already|just)\s+|get a chance to\s+)?' + action + r'\b', lower):
            return (('Nếu đã làm', f'Yes, {done}'), ('Nếu chưa làm', f'Not yet. {pending}'))
    status = re.search(r'\b(are you|is it|is this|is that)\s+(?:already\s+)?(done|finished|ready)\b', lower)
    if status:
        if status[2] == 'ready':
            if status[1] == 'are you':
                return (('Nếu đã sẵn sàng', "Yes, I'm ready."),
                        ('Nếu chưa sẵn sàng', "Not yet. I'll let you know when I'm ready."))
            return (('Nếu đã sẵn sàng', 'Yes, it’s ready.'),
                    ('Nếu chưa sẵn sàng', "Not yet. I'll share what's still needed before it's ready."))
        return (('Nếu đã làm', "Yes, I've finished." if status[1] == 'are you' else "Yes, it's finished."),
                ('Nếu chưa làm', "Not yet. I'll share an update on what's still open."))
    if re.search(r'\b(?:agree|okay with|ok with|good with|sound good|work for you|on board)\b', lower):
        return (('Đồng ý', "That works for me. Let's confirm the next step."),
                ('Đồng ý có điều kiện', f"I'm open to that. I'd like to double-check {subject} before we commit."))
    if (re.search(r'\bwhat (?:does|would|could|can we learn)\b', lower)
            and re.search(r'\b(?:high rejection rate|a lot of rejections|many rejections)\b', lower)):
        return (('Nhận xét', "A high rejection rate is a sign we should look into the reasons. "
                            "I'd group the rejections by reason and review the most common ones first."),)
    if re.search(r'\b(?:think|opinion|feedback|thoughts?|review|recommend|which|prefer)\b', lower):
        return (('Nhận xét', f"I'd like to review {subject} before giving a firm recommendation."),
                ('Đề xuất', "I'd compare the scope, timing, and risk before choosing an approach."))
    if re.search(r'\b(?:when|eta|deadline|how long|by (?:today|tomorrow|monday|friday))\b', lower):
        return (('Ước lượng', f"Let me check {subject} before giving you a time estimate."),)
    if re.search(r'\b(?:fix|solve|handle|debug|investigate|reproduce|why|how|failed|failing)\b', lower):
        action = 'check the failing request and its response' if topic == 'the API behavior' else (
            'check the logs and reproduce the issue' if topic in ('the logs', 'the reported issue') else
            f'review {subject} and identify the first step')
        return (('Đề xuất xử lý', f"I can {action}, then share what I find."),
                ('Cần thêm thông tin', 'The expected behavior and the steps to reproduce it would help me narrow this down.'))
    if re.search(r'\b(?:done|ready|status|finished|completed|update|did you)\b', lower):
        return (('Cập nhật', f"Let me verify where we are with {subject}. I'll share a confirmed update."),)
    if re.search(r'\b(?:can|could|would|will) you\b', lower):
        return (('Nhận xử lý', f"I can take a look at {subject} and confirm the next step."),)
    return (('Kiểm tra rồi phản hồi', f"I'll check {subject} and get back to you with what I find."),)

"""Create a synthetic speech fixture with a locally installed Windows voice."""
from pathlib import Path

import win32com.client

directory = Path(__file__).resolve().parents[1] / 'samples'
directory.mkdir(exist_ok=True)
path = directory / 'english-test.wav'
if path.exists():
    raise SystemExit(f'Test sample already exists: {path}')
voice = win32com.client.Dispatch('SAPI.SpVoice')
english = next(iter(voice.GetVoices('Language=409')), None)
if english is None:
    raise SystemExit('Install a US English Windows speech voice first.')
voice.Voice = english
stream = win32com.client.Dispatch('SAPI.SpFileStream')
stream.Format.Type = 22
stream.Open(str(path), 3)
try:
    voice.AudioOutputStream = stream
    voice.Speak('Can you send me the updated invoice by tomorrow? '
                'We need to review the deployment plan before the meeting.')
finally:
    stream.Close()

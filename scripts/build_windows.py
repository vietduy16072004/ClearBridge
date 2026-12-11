"""Build the Windows x64 executable from the pinned Python 3.12 environment."""
import importlib.util
import platform
import shutil
import sys
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from version import VERSION

if sys.platform != 'win32' or platform.machine().lower() not in ('amd64', 'x86_64'):
    raise SystemExit('Build on Windows x64 with 64-bit Python 3.12.')

build = ROOT / 'build'
build.mkdir(exist_ok=True)
vendor = build / 'vendor'
package = Path(importlib.util.find_spec('faster_whisper').origin).parent
shutil.copytree(package, vendor / 'faster_whisper', dirs_exist_ok=True)
audio = vendor / 'faster_whisper/audio.py'
source = audio.read_text(encoding='utf-8')
if source.count('\nimport av\n') != 1:
    raise RuntimeError('Unexpected Faster Whisper source. Use the pinned dependency version.')
# ClearBridge feeds mono PCM arrays to Whisper. The PyAV file decoder is unused
# and is optional in the frozen build. Leave the installed wheel intact.
audio.write_text(source.replace('\nimport av\n', '\ntry:\n    import av\nexcept ImportError:\n    av = None\n'),
                 encoding='utf-8')

version_tuple = tuple(map(int, VERSION.split('.'))) + (0,)
version_file = build / 'version-info.txt'
version_file.write_text(f'''VSVersionInfo(
  ffi=FixedFileInfo(filevers={version_tuple}, prodvers={version_tuple}, mask=0x3f,
                    flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904b0', [
    StringStruct('FileDescription', 'ClearBridge Offline Meeting Translator'),
    StringStruct('FileVersion', '{VERSION}'),
    StringStruct('InternalName', 'ClearBridge'),
    StringStruct('OriginalFilename', 'ClearBridge.exe'),
    StringStruct('ProductName', 'ClearBridge'),
    StringStruct('ProductVersion', '{VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])])''', encoding='utf-8')

args = [str(ROOT/'app.py'), '--name=ClearBridge', '--noconfirm', '--windowed', '--noupx',
        f'--icon={ROOT / "assets/clearbridge.ico"}', f'--version-file={version_file}',
        f'--add-data={ROOT / "assets/clearbridge.png"}:assets',
        f'--distpath={ROOT / "dist"}', f'--workpath={build}', f'--specpath={build}',
        f'--paths={vendor}', f'--paths={ROOT}',
        '--collect-data=faster_whisper', '--collect-all=ctranslate2',
        '--collect-all=pyaudiowpatch', '--collect-all=sentencepiece',
        '--collect-data=onnxruntime', '--collect-data=docx', '--hidden-import=send2trash.win.modern']
for module in ('av', 'torch', 'tensorflow', 'transformers', 'matplotlib', 'pandas',
               'cv2', 'sklearn', 'jax', 'torchvision', 'tkinter', 'IPython', 'pytest'):
    args.append(f'--exclude-module={module}')
PyInstaller.__main__.run(args)

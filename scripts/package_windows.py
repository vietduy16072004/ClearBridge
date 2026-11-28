"""Assemble the reviewed, offline Windows portable release and checksum."""
import argparse
import hashlib
from importlib import metadata
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from version import VERSION

EXCLUSIONS = re.compile(r'^(?:av(?:\.libs)?|av-.*\.dist-info)$', re.I)
WINDOWS_RUNTIME = re.compile(r'^(?:api-ms-win-.*|ucrtbase|msvcp140(?:_\d+)?|vcruntime140(?:_\d+)?|d3dcompiler_47)\.dll$', re.I)
MODEL_FILES = {
    'asr-base': ('config.json', 'model.bin', 'tokenizer.json', 'vocabulary.txt'),
    'asr-small': ('config.json', 'model.bin', 'tokenizer.json', 'vocabulary.txt'),
    'en-vi': ('config.json', 'model.bin', 'shared_vocabulary.json', 'source.spm', 'target.spm', 'vocab.json'),
    'vi-en': ('config.json', 'model.bin', 'shared_vocabulary.json', 'source.spm', 'target.spm', 'vocab.json'),
}


def entries(models):
    dist = ROOT / 'dist/ClearBridge'
    for folder in ('_internal',):
        for path in sorted((dist / folder).rglob('*')):
            if not path.is_file():
                continue
            relative = path.relative_to(dist)
            if any(EXCLUSIONS.fullmatch(part) for part in relative.parts):
                raise RuntimeError(f'Unexpected PyAV dependency in the Windows build: {relative}')
            if WINDOWS_RUNTIME.fullmatch(path.name):
                continue
            yield path, relative.as_posix()
    for file in ('ClearBridge.exe',):
        yield dist / file, file
    for file in ('LICENSE', 'THIRD-PARTY.txt', 'README.md', 'HUONG-DAN.md'):
        yield ROOT / file, file
    yield ROOT / 'assets/clearbridge.ico', 'assets/clearbridge.ico'
    yield ROOT / 'models/models.json', 'models/models.json'
    for model, names in MODEL_FILES.items():
        for file in names:
            yield models / model / file, f'models/{model}/{file}'


def licenses():
    for dist in metadata.distributions():
        name = dist.metadata['Name']
        if name.casefold() in {'av', 'pip'}:
            continue
        for file in dist.files or ():
            if not re.search(r'licen[cs]e|notice|copying', file.name, re.I):
                continue
            source = dist.locate_file(file)
            if source.is_file() and source.suffix.lower() in ('', '.txt', '.md', '.rst', '.html'):
                yield source, f'licenses/{name}/{file.name}'
    for path in sorted((ROOT / 'licenses').glob('*.txt')):
        yield path, 'licenses/' + path.name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models', type=Path, default=ROOT / 'models')
    args = parser.parse_args()
    release = ROOT / 'release'
    release.mkdir(exist_ok=True)
    archive = release / f'ClearBridge-{VERSION}-windows-x64.zip'
    included = set()
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=3) as zipped:
        for path, relative in (*entries(args.models), *licenses()):
            member = 'ClearBridge/' + relative
            if member.casefold() not in included:
                zipped.write(path, member)
                included.add(member.casefold())
    with archive.open('rb') as binary:
        sha256 = hashlib.file_digest(binary, 'sha256').hexdigest()
    (release / 'SHA256SUMS.txt').write_text(f'{sha256}  {archive.name}\n', encoding='ascii')
    print(f'{archive.name}: {archive.stat().st_size:,} bytes ({sha256})', flush=True)


if __name__ == '__main__':
    main()

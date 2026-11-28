"""Download pinned public weights and convert the Helsinki models to CTranslate2."""
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ['USE_TF'] = '0'
from ctranslate2.converters import TransformersConverter
from huggingface_hub import snapshot_download
from transformers import MarianTokenizer

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / 'models'


class MarianConverter(TransformersConverter):
    def load_model(self, model_class, model_name_or_path, **kwargs):
        kwargs['torch_dtype'] = kwargs.pop('dtype', None)
        return super().load_model(model_class, model_name_or_path, **kwargs)


def main():
    records = json.loads((MODELS / 'models.json').read_text(encoding='utf-8'))
    for name, key in [('asr-base', 'fast_asr'), ('asr-small', 'asr'), ('en-vi', 'translation'),
                      ('vi-en', 'reverse_translation')]:
        target = MODELS / name
        if (target / 'model.bin').is_file():
            continue
        with TemporaryDirectory(dir=MODELS) as temp:
            stage = Path(temp) / 'weights'
            repo, rev = records[f'{key}_repo'], records[f'{key}_revision']
            print(f'Preparing {repo} @ {rev}', flush=True)
            if name.startswith('asr-'):
                filenames = ['config.json', 'model.bin', 'tokenizer.json', 'vocabulary.txt']
                source = Path(snapshot_download(repo, revision=rev, allow_patterns=filenames))
                stage.mkdir()
                for filename in filenames:
                    shutil.copy2(source / filename, stage / filename)
            else:
                filenames = ['config.json', 'generation_config.json', 'tokenizer_config.json',
                             'vocab.json', '*.spm', 'pytorch_model.bin']
                source = snapshot_download(repo, revision=rev, allow_patterns=filenames)
                MarianConverter(source).convert(str(stage), quantization='int8')
                MarianTokenizer.from_pretrained(source).save_pretrained(stage)
            stage.rename(target)


if __name__ == '__main__':
    main()

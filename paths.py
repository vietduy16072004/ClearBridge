"""All persistent and temporary app data live in one user-requested directory."""
import os
from pathlib import Path

HOME_DIR = Path(os.environ.get('CLEARBRIDGE_HOME') or
                Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'ClearBridge')
DATA_DIR = HOME_DIR / 'Data'
CONFIG_DIR = DATA_DIR / 'Config'
LOG_DIR = DATA_DIR / 'Logs'
TEMP_DIR = DATA_DIR / 'Temporary'
DRAFT_DIR = HOME_DIR / 'Drafts'
EXPORT_DIR = HOME_DIR / 'Exports'


def ensure_dirs():
    for directory in [CONFIG_DIR, LOG_DIR, TEMP_DIR, DRAFT_DIR, EXPORT_DIR]:
        directory.mkdir(parents=True, exist_ok=True)
    os.environ['TEMP'] = os.environ['TMP'] = str(TEMP_DIR)
    os.environ['HF_HOME'] = str(DATA_DIR / 'Cache' / 'HuggingFace')
    os.environ['XDG_CACHE_HOME'] = str(DATA_DIR / 'Cache')

"""All persistent and temporary app data live in one user-requested directory."""
import os
import sys
from pathlib import Path

def data_home():
    if configured := os.environ.get('CLEARBRIDGE_HOME'):
        return Path(configured)
    if getattr(sys, 'frozen', False):
        install = Path(sys.executable).parent
        marker = install / 'clearbridge-home.txt'
        if marker.is_file():
            if configured := marker.read_text(encoding='utf-8-sig').strip():
                return (install / configured).resolve()
    return Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'ClearBridge'


HOME_DIR = data_home()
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

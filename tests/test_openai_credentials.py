import subprocess
import sys
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import pywintypes

from openai_credentials import CredentialStore, CredentialStoreError


class CredentialStoreTests(unittest.TestCase):
    def test_local_vault_round_trip_across_processes_and_delete(self):
        target = 'ClearBridge:Test:' + uuid.uuid4().hex
        store = CredentialStore(target)
        try:
            self.assertEqual(store.read(), '')
            store.write('test-placeholder-key')
            check = ('import sys; from openai_credentials import CredentialStore; '
                     'assert CredentialStore(sys.argv[1]).read() == "test-placeholder-key"')
            subprocess.run([sys.executable, '-c', check, target],
                           cwd=Path(__file__).resolve().parents[1], check=True)
            store.delete()
            self.assertEqual(store.read(), '')
            store.delete()
        finally:
            store.delete()

    def test_windows_error_is_reported_without_sensitive_details(self):
        error = pywintypes.error(5, 'CredWrite', 'test-placeholder-key')
        with patch('win32cred.CredWrite', side_effect=error):
            with self.assertRaises(CredentialStoreError) as failure:
                CredentialStore('ClearBridge:Test').write('test-placeholder-key')
        self.assertNotIn('test-placeholder-key', str(failure.exception))

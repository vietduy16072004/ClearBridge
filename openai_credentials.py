"""Store only the ClearBridge OpenAI credential in the current Windows user's vault."""
import pywintypes
import win32cred
import winerror


class CredentialStoreError(Exception):
    """A localized UI can report this failure without exposing any secret."""


class CredentialStore:
    def __init__(self, target='ClearBridge:OpenAI API Key'):
        self.target = target

    def read(self):
        try:
            item = win32cred.CredRead(self.target, win32cred.CRED_TYPE_GENERIC, 0)
            return item['CredentialBlob'].decode('utf-16-le')
        except pywintypes.error as error:
            if error.winerror == winerror.ERROR_NOT_FOUND:
                return ''
            raise CredentialStoreError from None
        except (KeyError, AttributeError, UnicodeError):
            raise CredentialStoreError from None

    def write(self, key):
        try:
            win32cred.CredWrite({
                'Type': win32cred.CRED_TYPE_GENERIC,
                'TargetName': self.target,
                'CredentialBlob': key,
                'Persist': win32cred.CRED_PERSIST_LOCAL_MACHINE,
            }, 0)
        except (pywintypes.error, TypeError, UnicodeError):
            raise CredentialStoreError from None

    def delete(self):
        try:
            win32cred.CredDelete(self.target, win32cred.CRED_TYPE_GENERIC, 0)
        except pywintypes.error as error:
            if error.winerror != winerror.ERROR_NOT_FOUND:
                raise CredentialStoreError from None

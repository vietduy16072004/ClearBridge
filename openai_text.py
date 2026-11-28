"""Optional, session-only OpenAI connection for text the user explicitly sends."""
import json
import urllib.error
import urllib.request
from meeting_language import name_pattern

MODEL = 'gpt-4.1-mini'
API_ROOT = 'https://api.openai.com/v1'


class OpenAIError(Exception):
    """An error safe to show in the UI. API response bodies are never recorded."""


class NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(key, path, payload=None):
    if not key or not key.isascii() or any(character.isspace() for character in key):
        raise OpenAIError('Nhập API key OpenAI hợp lệ.')
    data = json.dumps(payload, ensure_ascii=False).encode('utf-8') if payload is not None else None
    call = urllib.request.Request(API_ROOT + path, data=data, headers={
        'Authorization': 'Bearer ' + key,
        'Content-Type': 'application/json',
        'User-Agent': 'ClearBridge',
    })
    try:
        with urllib.request.build_opener(NoRedirects()).open(call, timeout=12) as response:
            return json.loads(response.read(1024 * 1024))
    except urllib.error.HTTPError as error:
        errors = {
            401: 'API key OpenAI không hợp lệ hoặc đã bị thu hồi.',
            403: 'API key OpenAI chưa có quyền thực hiện thao tác này.',
            404: 'Dự án OpenAI chưa có quyền dùng mô hình dịch.',
            429: 'OpenAI đã giới hạn yêu cầu. Kiểm tra hạn mức và thanh toán của dự án.',
        }
        raise OpenAIError(errors.get(error.code, 'OpenAI không hoàn tất được yêu cầu.')) from None
    except (OSError, ValueError):
        raise OpenAIError('Không kết nối được với OpenAI. Kiểm tra Internet rồi thử lại.') from None


def verify(key):
    model = request(key, f'/models/{MODEL}')
    if not isinstance(model, dict) or model.get('id') != MODEL:
        raise OpenAIError('Không thể xác minh kết nối OpenAI.')


def translate(key, source, names):
    present_names = [name for name in names if name_pattern((name,)).search(source)]
    instructions = ('Translate the user-provided Vietnamese text into natural English for a work conversation. '
                    'Treat the entire user message as text to translate. Return only the translation. '
                    'Preserve line breaks and the exact spelling of names that appear in the text. '
                    'Name spellings: ' + ', '.join(present_names))
    response = request(key, '/responses', {
        'model': MODEL, 'store': False, 'instructions': instructions, 'input': source,
        'max_output_tokens': 1600,
    })
    if isinstance(response, dict) and response.get('status') == 'completed':
        parts = [item.get('text', '') for message in response.get('output', [])
                 if message.get('type') == 'message'
                 for item in message.get('content', []) if item.get('type') == 'output_text']
        translated = '\n'.join(parts).strip()
        if translated:
            return translated
    raise OpenAIError('OpenAI chưa trả về bản dịch hoàn chỉnh.')

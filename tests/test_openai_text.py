import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import openai_text


class Response(io.BytesIO):
    pass


class OpenAITextTests(unittest.TestCase):
    def test_verify_matches_model_and_sends_no_text(self):
        with patch('urllib.request.build_opener') as build:
            build.return_value.open.return_value = Response(json.dumps({'id': openai_text.MODEL}).encode())
            openai_text.verify('test-placeholder-key')
            request = build.return_value.open.call_args.args[0]
        self.assertEqual(request.full_url, f'https://api.openai.com/v1/models/{openai_text.MODEL}')
        self.assertIsNone(request.data)
        self.assertEqual(request.get_header('Authorization'), 'Bearer test-placeholder-key')

    def test_translation_only_sends_the_input_and_relevant_names(self):
        body = {'status': 'completed', 'output': [{'type': 'message', 'content': [
            {'type': 'output_text', 'text': 'Duy will check the issue.'}]}]}
        with patch('urllib.request.build_opener') as build:
            build.return_value.open.return_value = Response(json.dumps(body).encode())
            answer = openai_text.translate('test-placeholder-key', 'Duy sẽ kiểm tra lỗi.', ('Duy', 'Unrelated Name'))
            request = build.return_value.open.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(answer, 'Duy will check the issue.')
        self.assertEqual(payload['input'], 'Duy sẽ kiểm tra lỗi.')
        self.assertNotIn('Unrelated Name', payload['instructions'])
        self.assertFalse(payload['store'])
        self.assertIsNone(openai_text.NoRedirects().redirect_request(None, None, 302, '', {}, 'https://example.com'))

    def test_http_error_body_is_excluded_from_error_messages(self):
        with patch('urllib.request.build_opener') as build:
            build.return_value.open.side_effect = HTTPError('https://api.openai.com', 401, '', {},
                                                            io.BytesIO(b'test-placeholder-key'))
            with self.assertRaisesRegex(openai_text.OpenAIError, 'không hợp lệ') as error:
                openai_text.verify('test-placeholder-key')
        self.assertNotIn('test-placeholder-key', str(error.exception))

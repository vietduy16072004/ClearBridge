import unittest
from types import SimpleNamespace

from storage import markdown_to_document, transcript_text


class TranscriptExportTests(unittest.TestCase):
    def test_literal_entities_survive_markdown_to_word(self):
        text = 'Điều kiện A &amp; B, &copy; và C & D'
        cap = SimpleNamespace(final=True, uncertain=False, translation=text)
        rows = [((1, 1), cap)]
        markdown = transcript_text(rows, markdown=True, timestamps=False)
        document = markdown_to_document(markdown)
        self.assertEqual(document.paragraphs[-1].text, text)
        self.assertIn(text, transcript_text(rows, timestamps=False))

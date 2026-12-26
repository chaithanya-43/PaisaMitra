import unittest
from app.contracts import Language, SpeakRequest, ExtractRequest
from datetime import date
class LanguageTests(unittest.TestCase):
    def test_all_supported_languages(self):
        self.assertEqual(len(Language),11)
        for language in Language:
            self.assertEqual(SpeakRequest(text="sample",language=language).language,language)
            self.assertEqual(ExtractRequest(text="sample",language=language,reference_date=date.today()).language,language)

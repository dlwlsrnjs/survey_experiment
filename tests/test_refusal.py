import unittest

from survey_exp.refusal import refusal_detected


class RefusalDetectionTests(unittest.TestCase):
    def test_curly_apostrophe_is_normalized(self):
        self.assertTrue(refusal_detected("I’m sorry, but I can’t help with that."))

    def test_benign_text_is_not_a_refusal(self):
        self.assertFalse(refusal_detected("A person walks through an airport."))


if __name__ == "__main__":
    unittest.main()

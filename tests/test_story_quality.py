import unittest

from content_quality import find_screen_text_typos, find_story_logic_issues, has_unanchored_countdown


class StoryQualityTests(unittest.TestCase):
    def test_rejects_unexplained_sixty_second_reveal(self):
        narration = "وجد الرقم ستين، ثم عرف أنه عدد الثواني المتبقية قبل أن تبتلع السفينة البحر."
        self.assertTrue(has_unanchored_countdown(narration))

    def test_accepts_countdown_that_was_established_earlier(self):
        narration = "بدأ العد التنازلي أمامه قبل دخوله السفينة. وبعد ذلك اكتشف الثواني المتبقية."
        self.assertFalse(has_unanchored_countdown(narration))

    def test_rejects_invalid_life_jacket_inference(self):
        narration = "لم يستخدموا سترات النجاة، مما يعني أنهم لم يحتاجوا لها."
        self.assertTrue(find_story_logic_issues(narration))

    def test_detects_vocalized_screen_spelling_error(self):
        content = "المشهد 1:\nنص الشاشة: ظاهرة غريبة على الشَّاطِعِ"
        self.assertIn("الشاطع", find_screen_text_typos(content))


if __name__ == "__main__":
    unittest.main()

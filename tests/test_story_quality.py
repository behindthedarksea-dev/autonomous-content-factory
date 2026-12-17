import unittest

from content_quality import find_screen_text_typos, find_story_logic_issues, has_unanchored_countdown, has_complete_logic_audit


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


    def test_requires_three_verbatim_clues_and_a_clear_answer(self):
        narration = "وجد الباب الخشبي مفتوحا تماما وسمع صوت المطر الغزير بوضوح ورأى آثار الطين قرب النافذة ثم فهم الحقيقة."
        content = """مخطط الحل للمراجعة فقط:
الإجابة النهائية: دخل اللص من النافذة
الدليل الأول: وجد الباب الخشبي مفتوحا تماما
تفسير الدليل الأول: الباب لم يكن مغلقا
الدليل الثاني: سمع صوت المطر الغزير بوضوح
تفسير الدليل الثاني: المطر كان يهطل
الدليل الثالث: رأى آثار الطين قرب النافذة
تفسير الدليل الثالث: القادم دخل من الخارج
النص الصوتي:
""" + narration
        passed, issues = has_complete_logic_audit(content, narration)
        self.assertTrue(passed, issues)

    def test_rejects_clue_not_present_in_narration(self):
        narration = "وجد الباب الخشبي مفتوحا تماما وسمع صوت المطر الغزير بوضوح ورأى آثار الطين قرب النافذة ثم فهم الحقيقة."
        content = """مخطط الحل للمراجعة فقط:
الإجابة النهائية: دخل اللص من النافذة
الدليل الأول: وجد الباب الخشبي مفتوحا تماما
تفسير الدليل الأول: الباب لم يكن مغلقا
الدليل الثاني: رأى ضوءا أزرق خلف الباب
تفسير الدليل الثاني: الضوء كشف مكان اللص
الدليل الثالث: رأى آثار الطين قرب النافذة
تفسير الدليل الثالث: القادم دخل من الخارج
النص الصوتي:
""" + narration
        passed, issues = has_complete_logic_audit(content, narration)
        self.assertFalse(passed)
        self.assertTrue(issues)


if __name__ == "__main__":
    unittest.main()

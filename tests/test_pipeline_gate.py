import hashlib
import unittest
from pipeline_gate import validate_content, validate_report

def sample(kind="لغز ذكاء له حل عادل"):
    fiction_line = "هذا سيناريو خيالي بالكامل وليس واقعة حقيقية.\\n" if "خيالي" in kind else ""
    voice = ("ركز في الصورة جيدًا، لأن تفصيلة واحدة فقط ستكشف لك من يكذب. أمامك ثلاثة أشخاص، وكل واحد يروي ما حدث بطريقة مختلفة. "
             "الأول يقول إنه كان خارج المكان طوال الوقت. الثاني يؤكد أنه لم ير أي شيء، ولم يسمع صوتًا. "
             "أما الثالث فيقول إن الباب كان مفتوحًا عندما وصل. أمامك الآن دليل واحد ظاهر في الصورة، لكنه كافٍ لو انتبهت له. "
             "لا تتسرع في الحكم، وراجع كلام كل شخص مرة ثانية. فكر: أي رواية لا تتفق مع الدليل؟ "
             "اكتب رقم الشخص الذي تشك فيه قبل أن تكمل. بعد لحظات سنكشف الإجابة، والأهم سنشرح لماذا لا يمكن أن يكون شخص آخر هو المسؤول. هل وصلت للحل؟")
    scenes = []
    for i in range(1, 6):
        start=(i-1)*10
        end=i*10
        scenes.append(f"المشهد {i}:\\nالتوقيت: 00:{start:02d} - 00:{end:02d}\\nالوصف البصري: وصف مشهد واضح ومحدد\\nLeonardo image prompt: cinematic mystery scene, vertical 9:16, no text\\nالنص على الشاشة: ركز جيدًا\\nالصوت والمؤثرات: subtle suspense hit")
    return """العنوان: هل تقدر تكتشف السر؟
نوع المحتوى: """ + kind + """
هدف التفاعل: زيادة التعليقات
فكرة الفيديو: تحدي قصير وواضح
الخطاف (أول ثانيتين): ركز في التفاصيل
النص الصوتي:
""" + voice + """
المشاهد:
""" + fiction_line + "\\n".join(scenes) + """
لحظة التفاعل: اكتب رقم الشخص
الحل أو الكشف النهائي: الحل هو الشخص الثالث لأن وصفه للباب يناقض الدليل الظاهر في المشهد، وهذا يفسر القرائن السابقة بوضوح.
الموسيقى: موسيقى توتر هادئة ومؤثرات انتقال قصيرة.
وصف المنشور: هل اكتشفت التفصيلة قبل الكشف؟ اكتب إجابتك.
تعليق مثبت مقترح: اكتب إجابتك وسبب اختيارك في التعليقات.
دعوة المتابعة: تابع Behind The Dark Sea عشان يوصلك التحدي القادم.
الهاشتاجات: #لغز #تحدي #ذكاء
المصادر: لا ينطبق - محتوى ترفيهي/خيالي
"""

class PipelineGateTests(unittest.TestCase):
    def test_complete_entertainment_package_passes(self):
        self.assertEqual(validate_content(sample()), [])
    def test_missing_cta_fails(self):
        self.assertTrue(validate_content(sample().replace("دعوة المتابعة: تابع Behind The Dark Sea عشان يوصلك التحدي القادم.", "دعوة المتابعة:")))
    def test_too_few_scenes_fails(self):
        content = sample()
        content = content[:content.index("المشهد 5:")]
        self.assertTrue(validate_content(content))
    def test_short_voiceover_fails(self):
        self.assertTrue(validate_content(sample().replace(sample().split("النص الصوتي:\\n")[1].split("\\nالمشاهد:")[0], "ركز. هل عرفت؟")))
    def test_fiction_must_be_explicitly_labeled(self):
        content = sample("تحقيق تفاعلي خيالي").replace("هذا سيناريو خيالي بالكامل وليس واقعة حقيقية.", "هذه واقعة حقيقية.")
        self.assertTrue(validate_content(content))
    def test_labeled_fiction_passes(self):
        self.assertEqual(validate_content(sample("تحقيق تفاعلي خيالي")), [])
    def test_puzzle_requires_solution(self):
        content = sample().replace("الحل أو الكشف النهائي: الحل هو الشخص الثالث لأن وصفه للباب يناقض الدليل الظاهر في المشهد، وهذا يفسر القرائن السابقة بوضوح.", "الحل أو الكشف النهائي:")
        self.assertTrue(validate_content(content))
    def test_invalid_scene_timing_fails(self):
        self.assertTrue(validate_content(sample().replace("التوقيت: 00:00 - 00:10", "التوقيت: قريبًا")))
    def test_empty_scene_prompt_fails(self):
        self.assertTrue(validate_content(sample().replace("Leonardo image prompt: cinematic mystery scene, vertical 9:16, no text", "Leonardo image prompt:")))
    def test_typo_in_visual_hashtag_fails(self):
        self.assertTrue(validate_content(sample().replace("#لغز #تحدي #ذكاء", "#خدعة_نصرية #تحدي #ذكاء")))
    def test_report_must_match_content_and_hash(self):
        content = sample()
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        report = {"content_file":"content/a.md","mode":"creative_quality_review","content_sha256":digest,"status":"passed","checks_passed":True,"errors":[]}
        self.assertEqual(validate_report("content/a.md", content, report), [])
        self.assertTrue(validate_report("content/a.md", content+"changed", report))
    def test_report_must_be_approved(self):
        report = {"content_file":"content/a.md","mode":"creative_quality_review","content_sha256":"bad","status":"rejected","checks_passed":False,"errors":["bad"]}
        self.assertTrue(validate_report("content/a.md", sample(), report))

if __name__ == "__main__":
    unittest.main()

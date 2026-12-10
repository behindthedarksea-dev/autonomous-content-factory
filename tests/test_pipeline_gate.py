import unittest
from pipeline_gate import validate_content, validate_report

def sample(kind="لغز ذكاء له حل عادل"):
    fiction_line = "هذا سيناريو خيالي بالكامل وليس واقعة حقيقية.\n" if "خيالي" in kind else ""
    return """العنوان: هل تقدر تكتشف السر؟
نوع المحتوى: """ + kind + """
هدف التفاعل: التعليقات
فكرة الفيديو: تحدي قصير
الخطاف (أول ثانيتين): ركز في التفاصيل
النص الصوتي:
ركز في الصورة جيدًا، لأن تفصيلة واحدة فقط ستكشف لك من يكذب. أمامك ثلاثة أشخاص، وكل واحد يروي ما حدث بطريقة مختلفة. الأول يقول إنه كان خارج المكان طوال الوقت. الثاني يؤكد أنه لم ير أي شيء، ولم يسمع صوتًا. أما الثالث فيقول إن الباب كان مفتوحًا عندما وصل. أمامك الآن دليل واحد ظاهر في الصورة، لكنه كافٍ لو انتبهت له. لا تتسرع في الحكم، وراجع كلام كل شخص مرة ثانية. فكر: أي رواية لا تتفق مع الدليل؟ اكتب رقم الشخص الذي تشك فيه قبل أن تكمل. بعد لحظات سنكشف الإجابة، والأهم سنشرح لماذا لا يمكن أن يكون شخص آخر هو المسؤول. هل وصلت للحل؟
المشاهد:
""" + fiction_line + "\n".join([
f"المشهد {i}:\nالتوقيت: 0{i}:00\nالوصف البصري: وصف مشهد واضح ومحدد\nLeonardo image prompt: cinematic mystery scene, vertical 9:16, no text\nالنص على الشاشة: ركز جيدًا\nالصوت والمؤثرات: subtle suspense hit"
for i in range(1, 6)
]) + """
لحظة التفاعل: اكتب رقم الشخص
الحل أو الكشف النهائي: الحل هو الشخص الثالث لأن وصفه للباب يناقض الدليل الظاهر في المشهد، وهذا يفسر القرائن السابقة.
الموسيقى: موسيقى توتر هادئة
وصف المنشور: هل اكتشفت التفصيلة قبل الكشف؟
تعليق مثبت مقترح: اكتب إجابتك وسبب اختيارك
دعوة المتابعة: تابعنا لتحديات جديدة كل يوم
الهاشتاجات: #لغز #تحدي #ذكاء
المصادر: لا ينطبق - محتوى ترفيهي/خيالي
"""

class PipelineGateTests(unittest.TestCase):
    def test_complete_entertainment_package_passes(self):
        self.assertEqual(validate_content(sample()), [])
    def test_missing_cta_fails(self):
        self.assertTrue(validate_content(sample().replace("دعوة المتابعة: تابعنا لتحديات جديدة كل يوم", "دعوة المتابعة:")))
    def test_too_few_scenes_fails(self):
        content = sample()
        content = content[:content.index("المشهد 5:")]
        self.assertTrue(validate_content(content))
    def test_short_voiceover_fails(self):
        content = sample().replace(
            "ركز في الصورة جيدًا، لأن تفصيلة واحدة فقط ستكشف لك من يكذب. أمامك ثلاثة أشخاص، وكل واحد يروي ما حدث بطريقة مختلفة. الأول يقول إنه كان خارج المكان طوال الوقت. الثاني يؤكد أنه لم ير أي شيء، ولم يسمع صوتًا. أما الثالث فيقول إن الباب كان مفتوحًا عندما وصل. أمامك الآن دليل واحد ظاهر في الصورة، لكنه كافٍ لو انتبهت له. لا تتسرع في الحكم، وراجع كلام كل شخص مرة ثانية. فكر: أي رواية لا تتفق مع الدليل؟ اكتب رقم الشخص الذي تشك فيه قبل أن تكمل. بعد لحظات سنكشف الإجابة، والأهم سنشرح لماذا لا يمكن أن يكون شخص آخر هو المسؤول. هل وصلت للحل؟",
            "ركز. هل عرفت؟"
        )
        self.assertTrue(validate_content(content))
    def test_fiction_must_be_explicitly_labeled(self):
        content = sample("تحقيق تفاعلي خيالي").replace(
            "هذا سيناريو خيالي بالكامل وليس واقعة حقيقية.", "هذه واقعة حقيقية."
        )
        self.assertTrue(validate_content(content))
    def test_labeled_fiction_passes(self):
        self.assertEqual(validate_content(sample("تحقيق تفاعلي خيالي")), [])
    def test_puzzle_requires_solution(self):
        content = sample().replace(
            "الحل أو الكشف النهائي: الحل هو الشخص الثالث لأن وصفه للباب يناقض الدليل الظاهر في المشهد، وهذا يفسر القرائن السابقة.",
            "الحل أو الكشف النهائي:"
        )
        self.assertTrue(validate_content(content))
    def test_report_must_match_content_file(self):
        self.assertTrue(validate_report("content/a.md", {"content_file": "content/b.md", "mode": "creative_quality_review"}))
    def test_report_mode_required(self):
        self.assertTrue(validate_report("content/a.md", {"content_file": "content/a.md", "claims": []}))

if __name__ == "__main__":
    unittest.main()

import tempfile
import unittest
from pathlib import Path

from assemble_video import extract_narration, srt_timestamp, write_subtitles


class VideoAssemblyTests(unittest.TestCase):
    def test_extracts_arabic_narration(self):
        source = "# عنوان\nالنص الصوتي:\n(النص كاملًا)\nهذا اختبار طويل للنص الصوتي ويجب استخراجه بشكل صحيح من الحزمة، مع التأكد من أن الدالة تعيد كامل الفقرة كما هي دون حذف الكلمات أو تغيير ترتيبها، وهذا النص يتجاوز الحد الأدنى المطلوب للاختبار.\nالمشاهد:\nالمشهد 1"
        self.assertIn("هذا اختبار طويل للنص الصوتي", extract_narration(source))

    def test_rejects_missing_narration_section(self):
        with self.assertRaises(ValueError):
            extract_narration("لا يوجد قسم للنص الصوتي هنا")

    def test_srt_timestamp_format(self):
        self.assertEqual(srt_timestamp(65.25), "00:01:05,250")

    def test_writes_subtitles_covering_audio_duration(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "captions.srt"
            write_subtitles("واحد اثنان ثلاثة أربعة خمسة ستة سبعة", 12.0, target)
            content = target.read_text(encoding="utf-8-sig")
            self.assertIn("00:00:00,000 -->", content)
            self.assertIn("سبعة", content)
            self.assertTrue(content.strip().endswith("سبعة"))


if __name__ == "__main__":
    unittest.main()

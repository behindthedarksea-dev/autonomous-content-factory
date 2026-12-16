import tempfile
import unittest
from pathlib import Path

from assemble_video import extract_narration, extract_scene_intervals, srt_timestamp, write_subtitles


class VideoAssemblyTests(unittest.TestCase):
    def test_extracts_arabic_narration(self):
        source = "# عنوان\nالنص الصوتي:\n(النص كاملًا)\nهذا اختبار طويل للنص الصوتي ويجب استخراجه بشكل صحيح من الحزمة، مع التأكد من أن الدالة تعيد كامل الفقرة كما هي دون حذف الكلمات أو تغيير ترتيبها، وهذا النص يتجاوز الحد الأدنى المطلوب للاختبار.\nالمشاهد:\nالمشهد 1"
        self.assertIn("هذا اختبار طويل للنص الصوتي", extract_narration(source))

    def test_rejects_missing_narration_section(self):
        with self.assertRaises(ValueError):
            extract_narration("لا يوجد قسم للنص الصوتي هنا")


    def test_extracts_seven_consecutive_story_scene_intervals(self):
        source = "\\n".join([
            "المشهد 1 (00:00-00:21):",
            "المشهد 2 (00:21-00:43):",
            "المشهد 3 (00:43-01:04):",
            "المشهد 4 (01:04-01:26):",
            "المشهد 5 (01:26-01:47):",
            "المشهد 6 (01:47-02:09):",
            "المشهد 7 (02:09-02:30):",
        ])
        self.assertEqual(
            extract_scene_intervals(source),
            [(0, 21), (21, 43), (43, 64), (64, 86), (86, 107), (107, 129), (129, 150)],
        )

    def test_rejects_scene_timing_gaps(self):
        source = "\\n".join([
            "المشهد 1 (00:00-00:20):",
            "المشهد 2 (00:21-00:43):",
            "المشهد 3 (00:43-01:04):",
            "المشهد 4 (01:04-01:26):",
            "المشهد 5 (01:26-01:47):",
            "المشهد 6 (01:47-02:09):",
            "المشهد 7 (02:09-02:30):",
        ])
        with self.assertRaises(RuntimeError):
            extract_scene_intervals(source)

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

import tempfile
import unittest
from pathlib import Path

from assemble_video import extract_narration, extract_scene_intervals, srt_timestamp, write_subtitles


class VideoAssemblyTests(unittest.TestCase):
    def test_extracts_arabic_narration(self):
        spoken = " ".join(["هذا اختبار للنص الصوتي ويجب استخراجه بشكل صحيح دون حذف الكلمات أو تغيير ترتيبها"] * 16 + ["تمام"])
        source = "# عنوان\nالنص الصوتي:\n(النص كاملًا)\n" + spoken + "\nالمشاهد:\nالمشهد 1"
        self.assertIn("هذا اختبار للنص الصوتي", extract_narration(source))

    def test_removes_scene_timestamps_from_spoken_text(self):
        spoken = " ".join(["كلمة اختبار واضحة للنص الصوتي"] * 23)
        source = "النص الصوتي:\n(00:00 - 00:20) " + spoken + "\n(00:20 - 00:40) " + spoken + "\nالمشاهد:\nالمشهد 1"
        result = extract_narration(source)
        self.assertNotRegex(result, r"\d")
        self.assertNotIn("00:00", result)

    def test_rejects_narration_over_word_limit(self):
        source = "النص الصوتي:\n" + " ".join(["كلمة"] * 340) + "\nالمشاهد:\nالمشهد 1"
        with self.assertRaises(ValueError):
            extract_narration(source)

    def test_rejects_missing_narration_section(self):
        with self.assertRaises(ValueError):
            extract_narration("لا يوجد قسم للنص الصوتي هنا")


    def test_extracts_seven_consecutive_story_scene_intervals(self):
        source = "\n".join([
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
        source = "\n".join([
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

    def test_subtitles_remove_arabic_diacritics_but_keep_punctuation(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "captions.srt"
            narration = "هَذِهِ، لَيْلَةٌ. مُخِيفَةٌ!"
            alignment = {
                "characters": list(narration),
                "character_start_times_seconds": [i * 0.1 for i in range(len(narration))],
                "character_end_times_seconds": [(i + 1) * 0.1 for i in range(len(narration))],
            }
            write_subtitles(narration, alignment, 12.0, target)
            content = target.read_text(encoding="utf-8")
            self.assertIn("هذه،", content)
            self.assertIn("ليلة.", content)
            self.assertIn("مخيفة!", content)
            caption_lines = [line for line in content.splitlines() if "-->" not in line and not line.strip().isdigit() and line.strip()]
            self.assertTrue(caption_lines)
            self.assertRegex("\\n".join(caption_lines), r"[،.!]")

    def test_srt_timestamp_format(self):
        self.assertEqual(srt_timestamp(65.25), "00:01:05,250")

    def test_writes_subtitles_covering_audio_duration(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "captions.srt"
            narration = "واحد اثنان ثلاثة أربعة خمسة ستة سبعة"
            alignment = {
                "characters": list(narration),
                "character_start_times_seconds": [i * 0.1 for i in range(len(narration))],
                "character_end_times_seconds": [(i + 1) * 0.1 for i in range(len(narration))],
            }
            write_subtitles(narration, alignment, 12.0, target)
            content = target.read_text(encoding="utf-8")
            self.assertIn("00:00:00,000 -->", content)
            self.assertIn("سبعة", content)
            self.assertTrue(content.strip().endswith("سبعة"))
            self.assertIn("خمسة", content)
            self.assertEqual(content.count("-->"), 7)
            self.assertNotIn("\\ufeff", content)


if __name__ == "__main__":
    unittest.main()

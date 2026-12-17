import unittest

from content_format import normalize_scene_headings


class SceneHeadingNormalizationTests(unittest.TestCase):
    def test_converts_arabic_ordinals_to_numeric_scene_headings(self):
        source = "\n".join([
            "المشهد الأول:",
            "المشهد الثاني:",
            "المشهد الثالث:",
            "المشهد الرابع:",
            "المشهد الخامس:",
            "المشهد السادس:",
            "المشهد السابع:",
        ])
        result = normalize_scene_headings(source)
        self.assertIn("المشهد 1 (00:00-00:21):", result)
        self.assertIn("المشهد 2 (00:21-00:43):", result)
        self.assertIn("المشهد 7 (02:09-02:30):", result)
        self.assertEqual(result.count("المشهد "), 7)

    def test_preserves_existing_numeric_timing(self):
        source = "المشهد 2 (00:21-00:43):\nالوصف"
        self.assertEqual(normalize_scene_headings(source), source)

    def test_converts_arabic_indic_digits(self):
        source = "المشهد ٢ (00:21-00:43):"
        self.assertEqual(normalize_scene_headings(source), "المشهد 2 (00:21-00:43):")


if __name__ == "__main__":
    unittest.main()

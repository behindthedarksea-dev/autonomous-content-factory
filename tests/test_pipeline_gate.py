import unittest

from pipeline_gate import validate_report


class PipelineGateTests(unittest.TestCase):
    def test_unverified_claim_is_rejected(self):
        content = "نوع المحتوى: حقيقة علمية"
        report = {
            "claims": [{
                "assessment": {"status": "INSUFFICIENT_EVIDENCE"}
            }]
        }
        self.assertTrue(validate_report(content, report))

    def test_search_error_is_rejected(self):
        content = "نوع المحتوى: حقيقة علمية"
        report = {"claims": [{"search_error": "network unavailable"}]}
        self.assertTrue(validate_report(content, report))

    def test_scientific_content_without_claims_is_rejected(self):
        content = "نوع المحتوى: حقيقة علمية"
        self.assertTrue(validate_report(content, {"claims": []}))

    def test_non_scientific_content_without_claims_is_allowed(self):
        content = "نوع المحتوى: لغز بصري"
        self.assertEqual(validate_report(content, {"claims": []}), [])

    def test_supported_direct_evidence_with_matching_source_passes(self):
        content = "نوع المحتوى: حقيقة علمية"
        report = {
            "claims": [{
                "research_candidates": [{
                    "title": "A directly relevant study",
                    "doi": "10.1000/example",
                    "abstract": "An original investigation directly testing the stated claim."
                }],
                "assessment": {
                    "status": "SUPPORTED",
                    "components": [{
                        "status": "SUPPORTED",
                        "evidence_type": "DIRECT_EVIDENCE",
                        "evidence_titles": ["A directly relevant study"]
                    }]
                }
            }]
        }
        self.assertEqual(validate_report(content, report), [])


if __name__ == "__main__":
    unittest.main()

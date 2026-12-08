import unittest

from pipeline_gate import validate_report


class PipelineGateTests(unittest.TestCase):
    def setUp(self):
        self.scientific_content = "نوع المحتوى: حقيقة علمية مدهشة"

    def valid_report(self):
        return {
            "claims": [{
                "claim": "A testable scientific claim.",
                "research_candidates": [{
                    "title": "A directly relevant original study",
                    "doi": "https://doi.org/10.1000/example",
                    "abstract": "We conducted an experiment and measured the stated outcome.",
                    "type": "article",
                    "type_crossref": "journal-article"
                }],
                "assessment": {
                    "status": "SUPPORTED",
                    "components": [{
                        "claim_part": "The exact claim",
                        "status": "SUPPORTED",
                        "evidence_type": "DIRECT_EVIDENCE",
                        "evidence_titles": ["A directly relevant original study"]
                    }]
                }
            }]
        }

    def test_unverified_claim_is_rejected(self):
        report = self.valid_report()
        report["claims"][0]["assessment"]["status"] = "INSUFFICIENT_EVIDENCE"
        self.assertTrue(validate_report(self.scientific_content, report))

    def test_search_error_is_rejected(self):
        report = self.valid_report()
        report["claims"][0]["search_error"] = "network unavailable"
        self.assertTrue(validate_report(self.scientific_content, report))

    def test_scientific_content_without_claims_is_rejected(self):
        self.assertTrue(validate_report(self.scientific_content, {"claims": []}))

    def test_non_scientific_content_does_not_require_claims(self):
        self.assertEqual(
            validate_report("نوع المحتوى: لغز بصري", {"claims": []}), []
        )

    def test_difficult_choice_content_does_not_require_scientific_claims(self):
        self.assertEqual(
            validate_report("نوع المحتوى: موقف صعب واختيار بين قرارين", {"claims": []}), []
        )

    def test_fictional_interactive_investigation_does_not_require_scientific_claims(self):
        self.assertEqual(
            validate_report("نوع المحتوى: تحقيق تفاعلي خيالي", {"claims": []}), []
        )

    def test_scientific_gate_uses_explicit_type_label(self):
        report = self.valid_report()
        self.assertEqual(
            validate_report("نوع المحتوى: حقيقة علمية مدهشة", report), []
        )

    def test_supported_direct_evidence_with_matching_original_source_passes(self):
        self.assertEqual(validate_report(self.scientific_content, self.valid_report()), [])

    def test_review_cannot_be_used_as_direct_evidence(self):
        report = self.valid_report()
        report["claims"][0]["research_candidates"][0]["type"] = "review"
        self.assertTrue(validate_report(self.scientific_content, report))

    def test_indirect_evidence_is_rejected(self):
        report = self.valid_report()
        report["claims"][0]["assessment"]["components"][0]["evidence_type"] = "INDIRECT_EVIDENCE"
        self.assertTrue(validate_report(self.scientific_content, report))

    def test_unknown_or_unmatched_source_is_rejected(self):
        report = self.valid_report()
        report["claims"][0]["assessment"]["components"][0]["evidence_titles"] = ["Invented paper"]
        self.assertTrue(validate_report(self.scientific_content, report))

    def test_malformed_claim_record_is_rejected_without_crashing(self):
        self.assertTrue(validate_report(self.scientific_content, {"claims": ["not an object"]}))

    def test_malformed_component_is_rejected_without_crashing(self):
        report = self.valid_report()
        report["claims"][0]["assessment"]["components"] = [None]
        self.assertTrue(validate_report(self.scientific_content, report))


if __name__ == "__main__":
    unittest.main()

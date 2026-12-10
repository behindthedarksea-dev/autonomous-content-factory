import glob
import hashlib
import json
import os
from datetime import datetime, timezone
from pipeline_gate import validate_content

def get_latest_content():
    files = [p for p in glob.glob("content/*.md")
             if not os.path.basename(p).startswith("verification_report_")]
    if not files:
        raise RuntimeError("No content files found")
    path = max(files, key=os.path.getmtime)
    with open(path, encoding="utf-8") as handle:
        return path, handle.read()

def main():
    path, content = get_latest_content()
    errors = validate_content(content)
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "content_file": path,
        "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "mode": "creative_quality_review",
        "status": "passed" if not errors else "rejected",
        "checks_passed": not errors,
        "errors": errors,
        "checks": [
            "required_sections", "voiceover_length", "scene_fields_and_timing",
            "fiction_disclosure", "solution_quality", "cta", "hashtags",
            "factual_source_sanity", "common_language_and_claim_lints"
        ]
    }
    os.makedirs("content", exist_ok=True)
    name = "content/verification_report_" + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S") + ".json"
    with open(name, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    print("CREATIVE REVIEW:", report["status"].upper())
    for error in errors:
        print("REVIEW ISSUE:", error)
    print("CREATIVE REVIEW REPORT CREATED:", name)

if __name__ == "__main__":
    main()

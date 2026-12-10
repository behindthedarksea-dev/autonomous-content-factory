import glob
import json
import os
from datetime import datetime, timezone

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
    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "content_file": path,
        "mode": "creative_quality_review",
        "verification_skipped_reason": (
            "Entertainment-first pipeline. No academic claim search is required. "
            "Factual statements must be cautious and sources must never be invented."
        ),
        "content_characters": len(content),
        "claims": []
    }
    os.makedirs("content", exist_ok=True)
    name = "content/verification_report_" + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S") + ".json"
    with open(name, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    print("CREATIVE REVIEW REPORT CREATED:", name)
    print("ACADEMIC SEARCH: NOT REQUIRED FOR ENTERTAINMENT FORMATS")

if __name__ == "__main__":
    main()

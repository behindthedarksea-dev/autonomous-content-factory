import glob
import os
import re
import sys

def main():
    files = [p for p in glob.glob("content/*.md") if "verification_report_" not in p]
    if not files:
        raise RuntimeError("No generated content file found")
    latest = max(files, key=os.path.getmtime)
    with open(latest, encoding="utf-8") as f:
        content = f.read()

    checks = {
        "Arabic content exists": bool(re.search(r"[\u0600-\u06FF]{20,}", content)),
        "150-second target declared": "150 ثانية" in content,
        "voiceover section exists": "النص الصوتي:" in content,
        "10-scene plan exists": len(re.findall(r"المشهد\s+\d+\s*\(", content)) >= 10,
        "engagement question exists": "سؤال التفاعل:" in content,
        "post description exists": "وصف المنشور:" in content,
        "hashtags exist": "الهاشتاجات:" in content,
        "fiction labeling field exists": "هل القصة خيالية؟:" in content,
    }
    print(f"QUALITY CHECK: {latest}")
    for name, passed in checks.items():
        print(f'{"PASS" if passed else "FAIL"}: {name}')
    if not all(checks.values()):
        sys.exit("CONTENT QUALITY CHECK FAILED")
    print("CONTENT QUALITY CHECK PASSED")

if __name__ == "__main__":
    main()

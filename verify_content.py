import glob
import os
import re
import sys

from content_format import normalize_scene_headings
from content_quality import find_screen_text_typos, find_story_logic_issues, has_complete_logic_audit


EXPECTED_SCENE_TIMES = [
    "00:00-00:21",
    "00:21-00:43",
    "00:43-01:04",
    "01:04-01:26",
    "01:26-01:47",
    "01:47-02:09",
    "02:09-02:30",
]


def main():
    files = [p for p in glob.glob("content/*.md") if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.md", os.path.basename(p))]
    if not files:
        raise RuntimeError("No generated content file found")
    latest = max(files, key=lambda path: os.path.basename(path))  # ISO dates sort chronologically
    with open(latest, encoding="utf-8") as f:
        content = normalize_scene_headings(f.read())

    narration_match = re.search(r"النص الصوتي\s*:\s*(.*?)\n\s*المشاهد\s*:", content, flags=re.DOTALL)
    narration = narration_match.group(1).strip() if narration_match else ""
    narration = re.sub(r"^\(النص كاملًا\)\s*", "", narration)
    narration = re.sub(r"[\(（]?\s*\d{1,2}:\d{2}\s*[-–—]\s*\d{1,2}:\d{2}\s*[\)）]?\s*", "", narration)
    narration_words = len(narration.split())
    arabic_words = [word for word in narration.split() if any(0x0600 <= ord(char) <= 0x06FF for char in word)]
    vocalized_words = [word for word in arabic_words if any(0x064B <= ord(char) <= 0x065F or ord(char) == 0x0670 for char in word)]
    vocalization_ratio = len(vocalized_words) / max(1, len(arabic_words))
    fictional_label = re.search(r"هل القصة خيالية؟\s*:\s*(.*)", content)
    is_explicit_fiction = bool(fictional_label and re.search(r"نعم|خيالي|خيالية", fictional_label.group(1)))
    contradictory_real_claim = bool(is_explicit_fiction and re.search(r"هل.{0,20}(?:حقيقية|حقيقيّة)|(?:قصة|حكاية).{0,20}(?:حقيقية|حقيقيّة)", narration))
    invented_authority_claim = bool(re.search(r"يؤكد(?:ون)?\s+(?:الخبراء|العلماء)|أثبت(?:وا)?\s+(?:العلماء|الخبراء)|الدراسات\s+تؤكد", narration))
    scene_times = re.findall(r"المشهد\s+\d+\s*\((\d{2}:\d{2}-\d{2}:\d{2})\)", content)
    logic_issues = find_story_logic_issues(narration)
    screen_typos = find_screen_text_typos(content)
    logic_audit_passed, logic_audit_issues = has_complete_logic_audit(content, narration)

    checks = {
        "Arabic content exists": sum(1 for char in content if 0x0600 <= ord(char) <= 0x06FF) >= 100,
        "150-second maximum declared": "150 ثانية" in content,
        "voiceover section exists": "النص الصوتي:" in content,
        "spoken narration is 230-240 words for 0.8x narration": 230 <= narration_words <= 240,
        "spoken narration has near-complete Arabic vocalization (at least 95%)": vocalization_ratio >= 0.95,
        "spoken narration has no digits": not re.search(r"[0-9٠-٩۰-۹]", narration),
        "7-scene plan exists": len(re.findall(r"المشهد\s+\d+\s*\(", content)) == 7,
        "scene timings are continuous and cover the planned 150 seconds": scene_times == EXPECTED_SCENE_TIMES,
        "engagement question exists": "سؤال التفاعل:" in content,
        "post description exists": "وصف المنشور:" in content,
        "hashtags exist": "الهاشتاجات:" in content,
        "fiction labeling field exists": "هل القصة خيالية؟:" in content,
        "fiction label is not contradicted by narration": not contradictory_real_claim,
        "no fabricated expert/scientist attribution": not invented_authority_claim,
        "story clues and ending have no detected logic contradictions": not logic_issues,
        "three explicit clues are quoted in a separate logic audit": logic_audit_passed,
        "on-screen text has no detected common spelling errors": not screen_typos,
    }
    print(f"QUALITY CHECK: {latest}")
    for name, passed in checks.items():
        print(f'{"PASS" if passed else "FAIL"}: {name}')
    for issue in logic_issues:
        print(f"STORY LOGIC ISSUE: {issue}")
    for typo in screen_typos:
        print(f"SCREEN TEXT TYPO: {typo}")
    for issue in logic_audit_issues:
        print(f"LOGIC AUDIT ISSUE: {issue}")
    if not all(checks.values()):
        sys.exit("CONTENT QUALITY CHECK FAILED")
    print("CONTENT QUALITY CHECK PASSED")


if __name__ == "__main__":
    main()

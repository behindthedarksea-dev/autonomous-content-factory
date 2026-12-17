import re
from pathlib import Path

CONTENT_DIR = Path("content")
DATE_FILE = re.compile(r"^\d{4}-\d{2}-\d{2}\.md$")

def latest_story():
    files = sorted(p for p in CONTENT_DIR.glob("*.md") if DATE_FILE.fullmatch(p.name))
    if not files:
        raise FileNotFoundError("No manually prepared story found. Ask ChatGPT to create and save a dated content package first.")
    return files[-1]

def main():
    story = latest_story()
    prompts = CONTENT_DIR / f"{story.stem}_image_prompts.md"
    if not prompts.is_file():
        raise FileNotFoundError(
            f"Missing {prompts}. The story and its seven image prompts must be prepared in ChatGPT and saved together before production."
        )
    text = story.read_text(encoding="utf-8")
    required = ["العنوان:", "النص الصوتي:", "المشاهد:", "سؤال التفاعل:", "الهاشتاجات:"]
    missing = [section for section in required if section not in text]
    if missing:
        raise RuntimeError(f"Prepared story is missing required sections: {', '.join(missing)}")
    print(f"READY: using ChatGPT-authored story {story}")
    print(f"READY: paired image prompts {prompts}")
    print("No AI text-generation API is called by this step.")

if __name__ == "__main__":
    main()

import re
from pathlib import Path

CONTENT_DIR = Path("content")
DATE_FILE = re.compile(r"^\d{4}-\d{2}-\d{2}\.md$")

def latest_story():
    files = sorted(p for p in CONTENT_DIR.glob("*.md") if DATE_FILE.fullmatch(p.name))
    if not files:
        raise FileNotFoundError("No dated story file found in content/.")
    return files[-1]

def main():
    story = latest_story()
    prompt_file = CONTENT_DIR / f"{story.stem}_image_prompts.md"
    if not prompt_file.is_file():
        raise FileNotFoundError(
            f"Missing {prompt_file}. ChatGPT must provide seven ready-to-use image prompts with the story."
        )
    content = prompt_file.read_text(encoding="utf-8")
    headings = list(re.finditer(r"(?m)^##\s*المشهد\s+(\d+)\s*$", content))
    numbers = [int(m.group(1)) for m in headings]
    if numbers != list(range(1, 8)):
        raise RuntimeError(f"Expected image prompt headings 1-7 in order; found {numbers}")
    for index, match in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else content.find("## Negative prompt", match.end())
        if end < 0:
            raise RuntimeError("Shared ## Negative prompt section is missing.")
        words = content[match.end():end].strip().split()
        if len(words) < 45:
            raise RuntimeError(f"Image prompt for scene {index + 1} is too short ({len(words)} words).")
    if "## Negative prompt" not in content:
        raise RuntimeError("Shared negative prompt section is missing.")
    print(f"IMAGE_PROMPTS_READY: {prompt_file}")
    print("IMAGE_PROMPT_COUNT: 7")
    print("No AI text-generation API is called by this step.")

if __name__ == "__main__":
    main()

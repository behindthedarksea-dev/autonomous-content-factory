import os
import re
from datetime import datetime, timezone
from pathlib import Path
from google import genai

MODEL = "gemini-3.5-flash-lite"
STYLE = """
VISUAL IDENTITY — apply to every image consistently:
- Vertical 9:16 cinematic composition for Shorts/Reels.
- 70% deep black shadows, 20% extremely dark navy ocean-blue tones,
  8% gray fog, and only 2% dim white practical light.
- Netflix true-crime documentary atmosphere, subtle film grain,
  photorealistic cinematic lighting, high detail, strong readable focal point.
- No visible or identifiable human faces, no presenter looking at camera.
  Use anonymous back views, silhouettes, hands, or symbolic imagery when people
  are needed. Keep the same anonymous character wardrobe and silhouette across scenes.
- No words, captions, typography, logos, watermarks, borders, or UI text.
- One clear visual idea per frame, designed to work as a still image with
  gentle camera movement added later.
"""

def latest_content() -> Path:
    files = [p for p in Path("content").glob("*.md")
             if "image_prompts" not in p.name and "verification_report_" not in p.name]
    if not files:
        raise FileNotFoundError("No generated content file found in content/.")
    return max(files, key=lambda p: p.stat().st_mtime)

def extract_scenes(markdown: str):
    matches = re.findall(
        r"(?ms)^المشهد\s+(\d+)\s*\(([^)]+)\):\s*(.*?)(?=^المشهد\s+\d+\s*\(|^الموسيقى:|\Z)",
        markdown,
    )
    scenes = sorted(
        [(int(n), timing.strip(), body.strip()) for n, timing, body in matches if 1 <= int(n) <= 10],
        key=lambda item: item[0],
    )
    if [s[0] for s in scenes] != list(range(1, 11)):
        raise RuntimeError(f"Expected exactly 10 numbered scenes; found {[s[0] for s in scenes]}")
    return scenes

def build_prompt(scenes):
    scene_text = "\n\n".join(
        f"SCENE {number} ({timing}) — original Arabic direction:\n{body}"
        for number, timing, body in scenes
    )
    return f"""
You are a senior cinematic still-image prompt designer for Leonardo AI.
Turn the ten Arabic scene directions below into ten distinct, production-ready
ENGLISH image prompts. Preserve each scene's meaning and sequence; do not invent
new story events. Adapt any presenter/talking-head shot into anonymous cinematic
imagery or a faceless silhouette because the channel creator never appears on camera.

{STYLE}

For each scene:
- Make the composition specific: subject, environment, camera framing, lighting,
  depth, textures, and emotional tone.
- Make all ten images feel like one coherent film.
- Do not ask the image model to render any text; screen captions will be added in editing.
- Output exactly this format and nothing else:
## المشهد 1
[one detailed English prompt, at least 60 words]
...
## المشهد 10
[one detailed English prompt, at least 60 words]
## Negative prompt
[one shared concise negative prompt]

Original scenes:
{scene_text}
"""

def main():
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing.")
    source = latest_content()
    scenes = extract_scenes(source.read_text(encoding="utf-8"))
    client = genai.Client(api_key=api_key)
    result = client.interactions.create(model=MODEL, input=build_prompt(scenes))
    output = (result.output_text or "").strip()
    headings = list(re.finditer(r"(?m)^##\s*المشهد\s+(\d+)\s*$", output))
    numbers = [int(m.group(1)) for m in headings]
    if numbers != list(range(1, 11)):
        raise RuntimeError(f"Image prompt output must contain scenes 1-10 in order; got {numbers}")
    for index, match in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else output.find("## Negative prompt")
        if end < 0:
            end = len(output)
        if len(output[match.end():end].strip().split()) < 45:
            raise RuntimeError(f"Image prompt for scene {index + 1} is too short.")
    if "## Negative prompt" not in output:
        raise RuntimeError("Shared negative prompt section is missing.")

    destination = Path("content") / f"{source.stem}_image_prompts.md"
    document = (
        "# Leonardo AI — 10 Image Prompts\n\n"
        f"**Source content:** {source.as_posix()}\n"
        f"**Generated:** {datetime.now(timezone.utc).isoformat()}\n"
        "**Format:** Vertical 9:16 — one image per scene\n\n"
        f"{output}\n"
    )
    destination.write_text(document, encoding="utf-8")
    print(f"IMAGE_PROMPTS_SUCCESS: {destination}")
    print("IMAGE_PROMPT_COUNT: 10")
    print(f"IMAGE_PROMPT_WORDS: {len(output.split())}")

if __name__ == "__main__":
    main()

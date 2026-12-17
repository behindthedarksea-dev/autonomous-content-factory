import os
import re
from datetime import datetime, timezone
from pathlib import Path
from google import genai

MODEL = "gemini-3.5-flash-lite"
STYLE = """
LOCKED CHANNEL BRAND — NON-NEGOTIABLE COLOR GRADE FOR ALL SEVEN IMAGES:
- The frame must read as almost black at first glance: approximately 70% near-black
  shadow and darkness, 20% extremely deep midnight navy ocean blue, 8% desaturated
  charcoal-gray sea fog, and no more than 2% very dim neutral-white light.
- Black and midnight navy are the ONLY dominant colors. Gray fog is the only
  secondary atmospheric color. Keep saturation very low and exposure dark.
- Convert every lamp, bulb, window, moon, reflection, and practical light in the
  source scene into a weak, cold, neutral-white glow. Never use yellow, orange,
  amber, warm tungsten, gold, red, green, cyan, purple, or bright blue lighting.
- Every single frame must contain a clearly visible deep midnight-navy ocean-water
  element: visible water, a dark sea horizon, or a recognizable water reflection.
  This is mandatory even for indoor or land-based scenes; show it through a window,
  doorway, reflective surface, or distant background without changing the main action.
- Apply the palette to the entire image, including skin, clothing, walls, props,
  reflections, glass, and background. No colorful objects may become focal points.
- Vertical 9:16 cinematic composition for Shorts/Reels. Netflix true-crime
  documentary atmosphere, subtle film grain, photorealistic low-key lighting,
  high detail, one strong readable focal point.
- No visible or identifiable human faces, no presenter looking at camera.
  Use anonymous back views, silhouettes, hands, or symbolic imagery when people
  are needed. Keep the same anonymous character wardrobe and silhouette across scenes.
- No words, captions, typography, logos, watermarks, borders, or UI text.
- One clear visual idea per frame, designed to work as a still image with
  gentle camera movement added later.
"""

def latest_content() -> Path:
    files = [
        p for p in Path("content").glob("*.md")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.md", p.name)
    ]
    if not files:
        raise FileNotFoundError("No dated generated content file found in content/.")
    # GitHub checkout gives files similar mtimes; use the date in the filename.
    return max(files, key=lambda p: p.name)

def extract_scenes(markdown: str):
    # Parse by line boundaries rather than a multiline lookahead regex.
    lines = markdown.lstrip("\ufeff").splitlines()
    starts = []
    for index, line in enumerate(lines):
        match = re.match(r"^\s*المشهد\s*(\d+)\s*\(([^)]*)\)\s*:", line)
        if match:
            number = int(match.group(1))
            if 1 <= number <= 7:
                starts.append((number, match.group(2).strip(), index))
    scenes = []
    for position, (number, timing, line_index) in enumerate(starts):
        next_index = starts[position + 1][2] if position + 1 < len(starts) else len(lines)
        body_lines = lines[line_index + 1:next_index]
        body = "\n".join(body_lines).strip()
        # Stop at the music section after the final scene.
        body = re.split(r"(?m)^\s*الموسيقى\s*:", body, maxsplit=1)[0].strip()
        scenes.append((number, timing, body))
    scenes.sort(key=lambda item: item[0])
    numbers = [scene[0] for scene in scenes]
    if numbers != list(range(1, 8)):
        raise RuntimeError(
            f"Expected scenes 1-7 in {latest_content().name}; found {numbers}"
        )
    return scenes

def build_prompt(scenes):
    scene_text = "\n\n".join(
        f"SCENE {number} ({timing}) — original Arabic direction:\n{body}"
        for number, timing, body in scenes
    )
    return f"""
You are a senior cinematic still-image prompt designer for Leonardo AI.
Turn the seven Arabic scene directions below into seven distinct, production-ready
ENGLISH image prompts. Preserve each scene's meaning and sequence; do not invent
new story events. Adapt any presenter/talking-head shot into anonymous cinematic
imagery or a faceless silhouette because the channel creator never appears on camera.

{STYLE}

For each scene:
- Make the composition specific: subject, environment, camera framing, lighting,
  depth, textures, and emotional tone.
- Make all seven images feel like one coherent film with the exact same locked
  near-black / midnight-navy / charcoal-fog / dim-neutral-white color grade.
- The channel palette overrides any conflicting color or lighting mentioned in
  an original scene direction. Every scene must visibly include deep navy ocean
  water, a sea horizon, or a water reflection, including indoor scenes. Rewrite
  yellow tungsten lamps as tiny cold neutral-white glows; never preserve warm colors.
- Every prompt must explicitly require clearly visible midnight-navy ocean water
  or a recognizable sea horizon/reflection, repeat the 70/20/8/2 palette, and
  explicitly forbid warm yellow/orange light, saturated colors, bright exposure,
  grayscale, and colorful accents.
- Do not ask the image model to render any text; screen captions will be added in editing.
- Output exactly this format and nothing else:
## المشهد 1
[one detailed English prompt, at least 60 words]
...
## المشهد 7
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
    if numbers != list(range(1, 8)):
        raise RuntimeError(f"Image prompt output must contain scenes 1-7 in order; got {numbers}")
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
        "# Leonardo AI — 7 Image Prompts\n\n"
        f"**Source content:** {source.as_posix()}\n"
        f"**Generated:** {datetime.now(timezone.utc).isoformat()}\n"
        "**Format:** Vertical 9:16 — 7 images, one per story scene\n\n"
        f"{output}\n"
    )
    destination.write_text(document, encoding="utf-8")
    print(f"IMAGE_PROMPTS_SUCCESS: {destination}")
    print("IMAGE_PROMPT_COUNT: 7")
    print(f"IMAGE_PROMPT_WORDS: {len(output.split())}")

if __name__ == "__main__":
    main()

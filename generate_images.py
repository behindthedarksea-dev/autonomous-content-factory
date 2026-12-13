import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROMPT_DIR = Path("content")
STYLE_SUFFIX = (
    "Vertical 9:16 composition. Behind The Dark Sea visual identity: "
    "70% deep black shadows, 20% extremely dark navy ocean-blue tones, "
    "8% gray fog, and only 2% dim white practical light. Netflix true-crime "
    "documentary atmosphere, subtle film grain, photorealistic cinematic lighting. "
    "No text, captions, logos, watermarks, borders, or UI."
)

def latest_prompt_file():
    files = [
        p for p in PROMPT_DIR.glob("*_image_prompts.md")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}_image_prompts\.md", p.name)
    ]
    if not files:
        raise FileNotFoundError("No dated *_image_prompts.md file found.")
    return max(files, key=lambda p: p.name)

def extract_prompts(markdown):
    matches = list(re.finditer(r"(?m)^##\s*المشهد\s+(\d+)\s*$", markdown))
    numbers = [int(m.group(1)) for m in matches]
    if numbers != list(range(1, 11)):
        raise RuntimeError(f"Expected image prompts 1-10 in order; found {numbers}")
    prompts = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else markdown.find("## Negative prompt", match.end())
        if end < 0:
            end = len(markdown)
        prompt = markdown[match.end():end].strip()
        prompt = re.sub(r"^\[[^\]]*\]\s*", "", prompt)
        prompt = re.sub(r"\s+", " ", prompt).strip()
        if len(prompt) < 80:
            raise RuntimeError(f"Scene {i + 1} prompt is too short ({len(prompt)} chars).")
        combined = f"{prompt} {STYLE_SUFFIX}"
        if len(combined) > 2048:
            combined = prompt[:2048 - len(STYLE_SUFFIX) - 1].rstrip() + " " + STYLE_SUFFIX
        prompts.append(combined)
    return prompts

def post_image(endpoint, api_key, prompt, scene_number):
    payload = json.dumps({"prompt": prompt, "steps": 4}).encode("utf-8")
    request = urllib.request.Request(
        endpoint.rstrip("/") + "/ai/generate-image",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "BehindTheDarkSea-ContentFactory/1.0",
        },
        method="POST",
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                data = json.loads(response.read().decode("utf-8"))
            if not data.get("success") or not data.get("uploaded") or not data.get("id"):
                raise RuntimeError(f"Scene {scene_number}: Worker returned an incomplete upload response.")
            return data
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError) as error:
            if attempt == 2:
                raise RuntimeError(f"Scene {scene_number} image generation failed: {error}") from error
            time.sleep(5 * (attempt + 1))

def main():
    endpoint = os.environ.get("IMAGE_WORKER_URL", "").strip()
    api_key = os.environ.get("IMAGE_API_KEY", "").strip()
    if not endpoint.startswith("https://"):
        raise RuntimeError("IMAGE_WORKER_URL must be the public HTTPS Cloudflare Worker URL.")
    if not api_key:
        raise RuntimeError("IMAGE_API_KEY secret is missing.")
    source = latest_prompt_file()
    prompts = extract_prompts(source.read_text(encoding="utf-8"))
    results = []
    for scene_number, prompt in enumerate(prompts, start=1):
        print(f"Generating image {scene_number}/10...")
        result = post_image(endpoint, api_key, prompt, scene_number)
        results.append({
            "scene": scene_number,
            "name": result.get("name"),
            "file_id": result.get("id"),
            "mime_type": result.get("mimeType"),
            "size": result.get("size"),
            "drive_url": result.get("webViewLink"),
        })
        print(f"IMAGE_SAVED scene={scene_number} drive_url={result.get('webViewLink')}")
    output_dir = Path("content") / "images" / datetime.now(timezone.utc).strftime("%Y-%m-%d")
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "source_prompts": source.as_posix(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(results),
        "images": results,
    }
    manifest_path = output_dir / "image_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"IMAGE_GENERATION_SUCCESS: {len(results)} images saved to Google Drive")
    print(f"IMAGE_MANIFEST: {manifest_path}")

if __name__ == "__main__":
    main()

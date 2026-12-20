import base64
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageEnhance, ImageOps

PROMPT_DIR = Path("content")
OUTPUT_SIZE = (720, 1600)
MAX_IMAGE_BYTES = 20 * 1024 * 1024
CHANNEL_THEME_SUFFIX = (
    "MANDATORY CHANNEL COLOR IDENTITY — apply this palette visibly in the actual scene, not as a barely noticeable filter: "
    "approximately 70 percent near-black / deep black darkness; 20 percent clearly visible very deep navy blue "
    "(midnight navy, almost black but unmistakably blue) in suitable background areas, shadows, walls, clothing, "
    "or environmental surfaces that naturally belong in this exact scene; 8 percent muted fog gray in atmospheric "
    "haze or softly lit surfaces; and 2 percent dim soft-white light reserved for the real light source or practical "
    "lamp when appropriate. The navy blue must be visibly recognizable as deep blue, not neutral black or gray. "
    "Keep the overall image predominantly black. Do not invent an ocean, sea, ship, water, moon, fog, lamp, or any "
    "object that the scene itself does not call for; express the palette through existing scene elements and "
    "believable lighting. These percentages describe the approximate visual balance of the whole frame. "
)

STYLE_SUFFIX = (
    "Vertical 9:16 source composition for a final 9:20 master. Photorealistic cinematic documentary photography. "
    "Preserve the exact people, location, objects, and action described in the scene prompt. "
    "Keep recurring characters visually consistent when their appearance is specified. "
    "Use believable natural or practical lighting appropriate to the described location and time. "
    "Realistic textures, clear subject focus, coherent anatomy, and subtle film grain. "
    "Do not add scenery, locations, people, objects, or visual motifs that are not explicitly "
    "described in the scene prompt. No text, captions, logos, watermarks, borders, or UI. "
    "Full-bleed edge-to-edge vertical image: the actual scene must extend continuously to the top, "
    "bottom, left, and right edges of the canvas. Fill the entire 9:16 frame with scene content. "
    "Absolutely no letterboxing, pillarboxing, blank bands, empty margins, padding, inset frames, "
    "or artificial solid-color space at the top or bottom. Compose the subject and environment "
    "within the full-height frame, not inside a smaller image placed on a larger canvas. "
    "MANDATORY TIGHT PORTRAIT FRAMING: the main person or story object is the dominant subject, not the building. "
    "For a standing adult, use a medium-full portrait crop from approximately mid-thigh upward unless the action "
    "specifically requires showing the feet. The subject must occupy 80 to 90 percent of the image height, with "
    "the head close to the upper edge (about 5 to 8 percent headroom) and no large empty area below. "
    "Use a physically close camera and portrait-lens perspective. Never use a wide establishing shot, long shot, "
    "distant viewpoint, or tiny full-body figure. Show only a narrow amount of ceiling, floor, staircase, or shelves "
    "needed to identify the location and explain the action. Keep the face and story-relevant action visible. "
    "Do not sacrifice subject size to show architecture. The person or object must visually dominate the frame "
    "from near top to near bottom. Never leave large unused areas above the head or below the subject."
)


def latest_prompt_file():
    files = [
        p for p in PROMPT_DIR.glob("*_image_prompts.md")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}_image_prompts\.md", p.name)
    ]
    if not files:
        raise FileNotFoundError("No dated *_image_prompts.md file found.")
    return max(files, key=lambda p: p.name)


def clean_agnes_prompt(text):
    # Remove marine-scene sentences and explicit color/palette wording before
    # any prompt reaches Agnes. Preserve the scene's actual actions and lighting.
    marine_terms = re.compile(
        r"\b(?:sea|ocean|seascape|coastline|coast|beach|ship|boat|navy|"
        r"marine|seafront|waterfront)\b",
        re.IGNORECASE,
    )
    color_terms = re.compile(
        r"\b(?:black|white|gray|grey|blue|red|green|yellow|orange|purple|"
        r"pink|brown|cyan|magenta|teal|beige|gold|silver|dark|neutral|warm|cool|monochrome|"
        r"grayscale|colour|color|colors|colours|palette|tint|colorgrading|"
        r"colourgrading|desaturated|saturated)\b",
        re.IGNORECASE,
    )
    sentences = re.split(r"(?<=[.!?])\s+", text)
    sentences = [sentence for sentence in sentences if not marine_terms.search(sentence)]
    cleaned = " ".join(sentences)
    cleaned = color_terms.sub("", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_prompts(markdown):
    matches = list(re.finditer(r"(?m)^##\s*المشهد\s+(\d+)\s*$", markdown))
    numbers = [int(m.group(1)) for m in matches]
    if numbers != list(range(1, 8)):
        raise RuntimeError(f"Expected image prompts 1-7 in order; found {numbers}")
    prompts = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else markdown.find("## Negative prompt", match.end())
        if end < 0:
            end = len(markdown)
        prompt = markdown[match.end():end].strip()
        prompt = re.sub(r"^\[[^\]]*\]\s*", "", prompt)
        prompt = re.sub(r"\s+", " ", prompt).strip()
        prompt = clean_agnes_prompt(prompt)
        if len(prompt) < 80:
            raise RuntimeError(f"Scene {i + 1} prompt is too short after cleaning ({len(prompt)} chars).")
        base_prompt = clean_agnes_prompt(f"{prompt} {STYLE_SUFFIX}")
        if re.search(r"\\b(?:sea|ocean|seascape|coastline|beach|ship|boat|navy|"
                     r"black|white|gray|grey|blue|red|green|yellow|orange|purple|"
                     r"pink|brown|cyan|magenta|teal|beige|gold|silver|palette|tint)\\b",
                     base_prompt, re.IGNORECASE):
            raise RuntimeError(f"Scene {i + 1}: forbidden marine or color wording remains in the scene prompt.")
        combined = f"{base_prompt} {CHANNEL_THEME_SUFFIX}"
        if len(combined) > 2048:
            combined = combined[:2048].rstrip()
        prompts.append(combined)
    return prompts

def request_json(url, api_key, payload, timeout=240, max_attempts=6):
    body = json.dumps(payload).encode("utf-8")
    retryable_statuses = {408, 425, 429, 500, 502, 503, 504}
    for attempt in range(1, max_attempts + 1):
        request = urllib.request.Request(
            url,
            data=body,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "BehindTheDarkSea-ContentFactory/2.1",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
            if len(raw) > 24 * 1024 * 1024:
                raise RuntimeError("Worker response exceeded the 24 MB safety limit.")
            return json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as error:
            raw_error = error.read(16_384).decode("utf-8", errors="replace")
            detail = raw_error[:1200] if raw_error else "No response body."
            request_id = error.headers.get("x-request-id") or error.headers.get("request-id")
            upstream_status = None
            try:
                error_data = json.loads(raw_error)
                detail = str(error_data.get("error") or error_data.get("message") or detail)[:1200]
                upstream_status = error_data.get("upstream_status")
                request_id = error_data.get("request_id") or request_id
            except (json.JSONDecodeError, AttributeError):
                pass
            diagnostic = (
                f"HTTP {error.code}; upstream_status={upstream_status}; "
                f"request_id={request_id or 'unavailable'}; detail={detail}"
            )
            # A malformed upstream response may mean Agnes accepted and billed the
            # generation request but failed while returning its image. Retrying it
            # automatically could create duplicate billable images, so stop here.
            if "non-JSON response" in detail or "invalid JSON response" in detail:
                message = diagnostic + " Automatic retry stopped to avoid a possible duplicate image charge."
                print(f"IMAGE_SERVICE_NON_JSON_STOP: {message}", flush=True)
                raise RuntimeError(message) from error
            if error.code not in retryable_statuses or attempt == max_attempts:
                print(f"IMAGE_SERVICE_FAILURE: {diagnostic}", flush=True)
                raise RuntimeError(diagnostic) from error
            retry_after = error.headers.get("Retry-After")
            try:
                delay = max(1, min(120, int(retry_after))) if retry_after else min(60, 5 * (2 ** (attempt - 1)))
            except ValueError:
                delay = min(60, 5 * (2 ** (attempt - 1)))
            print(
                f"Temporary image-service failure ({diagnostic}); "
                f"retrying attempt {attempt + 1}/{max_attempts} in {delay}s...",
                flush=True,
            )
            time.sleep(delay)
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt == max_attempts:
                print(f"IMAGE_SERVICE_NETWORK_FAILURE: {error}", flush=True)
                raise
            delay = min(60, 5 * (2 ** (attempt - 1)))
            print(
                f"Temporary image-service network error ({error}); "
                f"retrying attempt {attempt + 1}/{max_attempts} in {delay}s...",
                flush=True,
            )
            time.sleep(delay)


def generate_source_image(api_key, prompt, scene_number):
    if not api_key:
        raise RuntimeError("AGNES_API_KEY GitHub secret is missing.")
    payload = {
        "model": "agnes-image-2.5-flash",
        "prompt": prompt,
        "size": "1K",
        "ratio": "9:16",
        "return_base64": True,
    }
    request = urllib.request.Request(
        "https://apihub.agnes-ai.com/v1/images/generations",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "BehindTheDarkSea-ContentFactory/3.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            raw = response.read(24 * 1024 * 1024 + 1)
            if len(raw) > 24 * 1024 * 1024:
                raise RuntimeError(f"Scene {scene_number}: Agnes response exceeded 24 MB.")
            result = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as error:
        raw_error = error.read(4000).decode("utf-8", errors="replace")
        retry_after = error.headers.get("Retry-After", "not provided")
        request_id = error.headers.get("x-request-id") or error.headers.get("request-id") or "unavailable"
        message = (
            f"Scene {scene_number}: direct Agnes API returned HTTP {error.code}; "
            f"Retry-After={retry_after}; request_id={request_id}; "
            f"body={raw_error[:1200]!r}."
        )
        # Do not retry 1015/429 automatically: a rejected or malformed response
        # may still correspond to a billed request, and repeated calls can worsen rate limits.
        if error.code == 429 or "1015" in raw_error:
            message += " Direct retry stopped to avoid further rate limiting or duplicate charges."
        raise RuntimeError(message) from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise RuntimeError(f"Scene {scene_number}: direct Agnes network error: {error}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Scene {scene_number}: Agnes returned invalid JSON.") from error

    image = (result.get("data") or [{}])[0].get("b64_json")
    if not image:
        detail = result.get("error") or result.get("message") or "response did not include data[0].b64_json"
        raise RuntimeError(f"Scene {scene_number}: Agnes image generation failed: {str(detail)[:1000]}")
    try:
        image_bytes = base64.b64decode(image, validate=True)
    except (ValueError, TypeError) as error:
        raise RuntimeError(f"Scene {scene_number}: Agnes returned invalid Base64 image data.") from error
    if not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
        raise RuntimeError(f"Scene {scene_number}: source image is empty or exceeds 20 MB.")
    return image_bytes

def apply_channel_theme(image):
    """
    Reinforce the channel's unmistakable midnight-navy palette while
    retaining scene details, natural textures, and readable faces.
    Prompt guidance requests the approximate 70/20/8/2 visual balance.
    """
    image = image.convert("RGB")
    image = ImageEnhance.Color(image).enhance(0.72)
    image = ImageEnhance.Contrast(image).enhance(1.18)
    image = ImageEnhance.Brightness(image).enhance(0.84)
    luminance = ImageOps.grayscale(image)
    graded = ImageOps.colorize(
        luminance,
        black="#020306",
        blackpoint=0,
        white="#aeb8c2",
        whitepoint=255,
        mid="#102747",
        midpoint=118,
    )
    image = Image.blend(image, graded, 0.58)
    return image


def finalize_png(source_bytes, scene_number):
    try:
        from io import BytesIO
        with Image.open(BytesIO(source_bytes)) as source:
            source.load()
            if source.format != "PNG":
                raise RuntimeError(f"Scene {scene_number}: Agnes output is not PNG.")
            width, height = source.size
            if width < 720 or height < 1280:
                raise RuntimeError(
                    f"Scene {scene_number}: source is only {width}x{height}; refusing to upscale beyond the native 1K source dimensions."
                )
            ratio = width / height
            target_ratio = 9 / 20
            if abs(ratio - (9 / 16)) <= 0.015:
                # Newly generated Agnes 9:16 source: crop to 9:20.
                crop_width = max(1, int(height * target_ratio))
                if crop_width > width:
                    raise RuntimeError(
                        f"Scene {scene_number}: source is too narrow for a 9:20 center crop."
                    )
                left = (width - crop_width) // 2
                prepared = source.crop((left, 0, left + crop_width, height))
            elif abs(ratio - target_ratio) <= 0.015:
                # Existing finalized Drive asset: already 9:20, do not crop again.
                prepared = source
            else:
                raise RuntimeError(
                    f"Scene {scene_number}: source ratio {width}:{height} is neither 9:16 nor 9:20."
                )
            final = prepared.convert("RGB").resize(
                OUTPUT_SIZE,
                resample=Image.Resampling.LANCZOS,
            )
            final = apply_channel_theme(final)
            output = BytesIO()
            final.save(output, format="PNG", optimize=True)
            result = output.getvalue()
    except OSError as error:
        raise RuntimeError(f"Scene {scene_number}: image file is corrupt or unreadable.") from error
    if len(result) > MAX_IMAGE_BYTES:
        raise RuntimeError(f"Scene {scene_number}: finalized PNG exceeds 20 MB.")
    with Image.open(BytesIO(result)) as check:
        if check.format != "PNG" or check.size != OUTPUT_SIZE:
            raise RuntimeError(f"Scene {scene_number}: final image validation failed.")
    return result


def upload_final_image(endpoint, api_key, image_bytes, scene_number):
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    filename = f"BehindDarkSea_Scene{scene_number:02d}_720x1600_{timestamp}.png"
    request = urllib.request.Request(
        endpoint.rstrip("/") + "/drive/upload",
        data=image_bytes,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "image/png",
            "Content-Length": str(len(image_bytes)),
            "X-File-Name": filename,
            "User-Agent": "BehindTheDarkSea-ContentFactory/2.0",
        },
        method="POST",
    )
    retryable_statuses = {408, 425, 429, 500, 502, 503, 504}
    for attempt in range(1, 5):
        try:
            with urllib.request.urlopen(request, timeout=240) as response:
                result = json.loads(response.read().decode("utf-8"))
            if not result.get("uploaded") or not result.get("id"):
                raise RuntimeError(f"Scene {scene_number}: Drive upload response was incomplete.")
            return result
        except urllib.error.HTTPError as error:
            # Capture the Worker response body and correlation headers so a 5xx
            # can be diagnosed from Actions logs without exposing credentials.
            raw_error = error.read(16_384).decode("utf-8", errors="replace")
            request_id = (
                error.headers.get("cf-ray")
                or error.headers.get("x-request-id")
                or error.headers.get("request-id")
                or "unavailable"
            )
            content_type = error.headers.get("Content-Type", "unknown")
            detail = raw_error[:2000] if raw_error else "No response body."
            try:
                error_data = json.loads(raw_error)
                detail = str(
                    error_data.get("error")
                    or error_data.get("message")
                    or error_data.get("detail")
                    or detail
                )[:2000]
                request_id = error_data.get("request_id") or request_id
            except (json.JSONDecodeError, AttributeError):
                pass
            diagnostic = (
                f"Drive upload failed: HTTP {error.code}; scene={scene_number}; "
                f"attempt={attempt}/4; request_id={request_id}; "
                f"content_type={content_type}; response={detail}"
            )
            print(f"DRIVE_UPLOAD_HTTP_ERROR: {diagnostic}", flush=True)
            if error.code not in retryable_statuses or attempt == 4:
                raise RuntimeError(diagnostic) from error
            delay = min(30, 3 * (2 ** (attempt - 1)))
            print(
                f"Temporary Drive upload failure; retrying attempt {attempt + 1}/4 in {delay}s...",
                flush=True,
            )
            time.sleep(delay)
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt == 4:
                raise
            delay = min(30, 3 * (2 ** (attempt - 1)))
            print(
                f"Temporary Drive upload network error for scene {scene_number} ({error}); "
                f"retrying attempt {attempt + 1}/4 in {delay}s...",
                flush=True,
            )
            time.sleep(delay)


def download_existing_image(endpoint, api_key, file_id, scene_number):
    url = endpoint.rstrip("/") + "/drive/download?file_id=" + quote(file_id, safe="")
    request = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {api_key}", "User-Agent": "BehindTheDarkSea-ContentFactory/2.2"},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=240) as response:
        data = response.read(MAX_IMAGE_BYTES + 1)
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise RuntimeError(f"Scene {scene_number}: resumed Drive image is empty or exceeds 20 MB.")
    # Older saved assets may be 736x1312. Normalize them to exact 9:20
    # before video assembly, just like newly generated images.
    return finalize_png(data, scene_number)


def main():
    endpoint = os.environ.get("IMAGE_WORKER_URL", "").strip()
    agnes_key = os.environ.get("AGNES_API_KEY", "").strip()
    drive_key = os.environ.get("MCP_API_KEY", "").strip()
    if not endpoint.startswith("https://"):
        raise RuntimeError("IMAGE_WORKER_URL must be the public HTTPS Cloudflare Worker URL.")
    if not drive_key:
        raise RuntimeError("MCP_API_KEY GitHub secret is missing. Add the same value used by the Cloudflare Worker.")
    source = latest_prompt_file()
    prompts = extract_prompts(source.read_text(encoding="utf-8"))
    results = []
    resume_ids = json.loads(os.environ.get("RESUME_IMAGE_FILE_IDS") or "{}")
    if not isinstance(resume_ids, dict):
        raise RuntimeError("RESUME_IMAGE_FILE_IDS must be a JSON object mapping scene numbers to Drive file IDs.")
    if not agnes_key and any(not resume_ids.get(str(i)) for i in range(1, 8)):
        raise RuntimeError("AGNES_API_KEY is required when any scene image must be generated rather than resumed.")
    interval = max(0, int(os.environ.get("IMAGE_REQUEST_INTERVAL_SECONDS", "150")))
    scene_limit = int(os.environ.get("IMAGE_SCENE_LIMIT", "7"))
    if scene_limit < 1 or scene_limit > 7:
        raise RuntimeError("IMAGE_SCENE_LIMIT must be between 1 and 7.")
    selected_prompts = prompts[:scene_limit]
    print(f"IMAGE_SCENE_LIMIT: generating {len(selected_prompts)} of 7 available scenes.")
    last_generation_started = None
    for scene_number, prompt in enumerate(selected_prompts, start=1):
        print(f"Preparing Agnes 1K image {scene_number}/7...")
        resumed_id = resume_ids.get(str(scene_number))
        if resumed_id:
            print(f"Resuming existing Drive image for scene {scene_number}; no Agnes generation request will be made.")
            final_bytes = download_existing_image(endpoint, drive_key, str(resumed_id), scene_number)
            local_image_dir = Path("video_assets") / "images"
            local_image_dir.mkdir(parents=True, exist_ok=True)
            local_image_path = local_image_dir / f"scene_{scene_number:02d}.png"
            local_image_path.write_bytes(final_bytes)
            results.append({
                "scene": scene_number,
                "name": f"BehindDarkSea_Scene{scene_number:02d}_resumed.png",
                "file_id": str(resumed_id),
                "mime_type": "image/png",
                "size": len(final_bytes),
                "width": OUTPUT_SIZE[0],
                "height": OUTPUT_SIZE[1],
                "drive_url": f"https://drive.google.com/file/d/{resumed_id}/view",
                "resumed": True,
            })
            print(f"IMAGE_RESUMED scene={scene_number} drive_file_id={resumed_id}")
            continue
        if last_generation_started is not None and interval:
            elapsed = time.monotonic() - last_generation_started
            wait = max(0, interval - elapsed)
            if wait:
                print(f"IMAGE_RATE_LIMIT_GUARD: waiting {int(wait)} seconds before the next Agnes request.")
                time.sleep(wait)
        print(f"Generating Agnes 1K image {scene_number}/7...")
        last_generation_started = time.monotonic()
        source_bytes = generate_source_image(agnes_key, prompt, scene_number)
        final_bytes = finalize_png(source_bytes, scene_number)
        local_image_dir = Path("video_assets") / "images"
        local_image_dir.mkdir(parents=True, exist_ok=True)
        local_image_path = local_image_dir / f"scene_{scene_number:02d}.png"
        local_image_path.write_bytes(final_bytes)
        print(f"LOCAL_IMAGE_READY: {local_image_path}")
        result = upload_final_image(endpoint, drive_key, final_bytes, scene_number)
        results.append({
            "scene": scene_number,
            "name": result.get("name"),
            "file_id": result.get("id"),
            "mime_type": result.get("mimeType"),
            "size": result.get("size"),
            "width": OUTPUT_SIZE[0],
            "height": OUTPUT_SIZE[1],
            "drive_url": result.get("webViewLink"),
        })
        print(f"IMAGE_SAVED scene={scene_number} dimensions=720x1600 drive_url={result.get('webViewLink')}")
    output_dir = Path("content") / "images" / datetime.now(timezone.utc).strftime("%Y-%m-%d")
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "source_prompts": source.as_posix(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(results),
        "final_dimensions": "720x1600 (exact 9:20; channel theme grade applied)",
        "images": results,
    }
    manifest_path = output_dir / "image_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"IMAGE_GENERATION_SUCCESS: {len(results)} finalized exact-9:20 720x1600 images with channel theme grade saved to Google Drive.")
    print(f"IMAGE_MANIFEST: {manifest_path}")


if __name__ == "__main__":
    main()

import base64
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API_KEY = os.environ.get("ELEVENLABS_API_KEY", "").strip()
VOICE_ID = os.environ.get("ELEVENLABS_VOICE_ID", "").strip()
MODEL_ID = os.environ.get("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2").strip()


def api_json(url: str, method: str = "GET", payload: bytes | None = None):
    headers = {"xi-api-key": API_KEY, "Accept": "application/json"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=payload, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            body = response.read()
            return json.loads(body.decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read(1200).decode("utf-8", errors="replace")
        if error.code == 401:
            raise RuntimeError("ElevenLabs authentication failed. Check the API key secret.") from error
        if error.code == 429:
            raise RuntimeError("ElevenLabs quota/rate limit reached. Audio generation paused; no account rotation was attempted.") from error
        raise RuntimeError(f"ElevenLabs API error HTTP {error.code}: {detail}") from error


def extract_narration(markdown: str) -> str:
    match = re.search(r"النص الصوتي\s*:\s*(.*?)\n\s*المشاهد\s*:", markdown, flags=re.DOTALL)
    if not match:
        raise ValueError("Could not find narration between النص الصوتي and المشاهد.")
    narration = match.group(1).strip()
    narration = re.sub(r"^\(النص كاملًا\)\s*", "", narration)
    narration = re.sub(
        r"[\(（]?\s*\d{1,2}:\d{2}\s*[-–—]\s*\d{1,2}:\d{2}\s*[\)）]?\s*",
        "", narration,
    )
    narration = re.sub(r"\s+", " ", narration).strip().replace("يححصلك", "يحصل لك")
    if len(narration) < 100:
        raise ValueError(f"Narration is unexpectedly short ({len(narration)} characters).")
    if re.search(r"[0-9٠-٩۰-۹]", narration):
        raise ValueError("Narration still contains digits after removing scene timestamps; TTS was not started.")
    words = len(narration.split())
    if not 140 <= words <= 150:
        raise ValueError(f"Narration must contain 140-150 spoken words at 0.8x speed for a maximum 150-second Short; found {words}.")
    return narration


def build_performance_text(narration: str) -> str:
    """Add restrained phrase-level pauses without changing subtitle source text."""
    text = re.sub(r"([.!؟])\\s+", r'\\1 <break time="0.38s" /> ', narration)
    text = re.sub(r"([،؛])\\s+", r'\\1 <break time="0.16s" /> ', text)
    return text.strip()


def check_exact_quota(required_characters: int, api_key: str) -> int:
    request = urllib.request.Request("https://api.elevenlabs.io/v1/user/subscription", headers={"xi-api-key": api_key, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError(f"Subscription check failed: {exc}") from exc
    if not isinstance(data, dict):
        raise RuntimeError("ElevenLabs returned an invalid subscription response; TTS was not started.")
    try:
        used = int(data["character_count"])
        limit = int(data["character_limit"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("ElevenLabs subscription response did not include valid character_count/character_limit values; TTS was not started.") from exc
    remaining = max(0, limit - used)
    print(f"ELEVENLABS_EXACT_QUOTA_CHECK: narration={required_characters} characters; remaining={remaining}; limit={limit}; status={data.get('status')}")
    if remaining < required_characters:
        raise RuntimeError(f"Insufficient balance: {remaining} characters remain; {required_characters} required.")
    return remaining



def save_temporary_drive_file(path: Path, mime_type: str) -> dict:
    endpoint = os.environ.get("IMAGE_WORKER_URL", "").strip()
    drive_key = os.environ.get("MCP_API_KEY", "").strip()
    if not endpoint.startswith("https://") or not drive_key:
        raise RuntimeError(
            "TEMPORARY_ASSET_BACKUP_FAILED: Google Drive backup is required before video assembly; "
            "IMAGE_WORKER_URL or MCP_API_KEY is missing."
        )
    data = path.read_bytes()
    if not data or len(data) > 100 * 1024 * 1024:
        raise RuntimeError(f"TEMPORARY_ASSET_BACKUP_FAILED: invalid file size for {path.name}.")
    request = urllib.request.Request(
        endpoint.rstrip("/") + "/drive/upload",
        data=data,
        headers={
            "Authorization": "Bearer " + drive_key,
            "Content-Type": mime_type,
            "Content-Length": str(len(data)),
            "X-File-Name": "TEMP_" + path.name,
            "User-Agent": "BehindTheDarkSea-TTS-Backup/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=240) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read(1200).decode("utf-8", errors="replace")
        raise RuntimeError(
            f"TEMPORARY_ASSET_BACKUP_FAILED: Google Drive rejected {path.name} "
            f"(HTTP {error.code}): {detail}"
        ) from error
    if not result.get("uploaded") or not result.get("id"):
        raise RuntimeError(f"TEMPORARY_ASSET_BACKUP_FAILED: Drive did not confirm {path.name}.")
    drive_url = result.get("webViewLink") or f"https://drive.google.com/file/d/{result['id']}/view"
    print(f"TEMPORARY_ASSET_SAVED_TO_DRIVE: {path.name} -> {drive_url}", flush=True)
    return result


def main() -> None:
    global API_KEY, VOICE_ID
    accounts = []
    for index in range(1, 7):
        suffix = "" if index == 1 else f"_{index}"
        key = os.environ.get("ELEVENLABS_API_KEY" + suffix, "").strip()
        voice = os.environ.get("ELEVENLABS_VOICE_ID" + suffix, "").strip() or os.environ.get("ELEVENLABS_VOICE_ID", "").strip()
        if key:
            accounts.append((index, key, voice))
    if not accounts:
        raise RuntimeError("Add at least ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID as GitHub Actions secrets.")
    today = datetime.now(timezone.utc)
    source = Path("content") / today.strftime("%Y-%m-%d.md")
    if not source.exists():
        # Only dated story-package files are valid narration sources.
        # Exclude *_image_prompts.md and other auxiliary Markdown files.
        candidates = sorted(
            path for path in Path("content").glob("*.md")
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.md", path.name)
        )
        if not candidates:
            raise FileNotFoundError("No dated content package (YYYY-MM-DD.md) was found.")
        source = candidates[-1]
    print(f"NARRATION_SOURCE_SELECTED: {source}", flush=True)
    narration = extract_narration(source.read_text(encoding="utf-8"))
    selected = None
    for index, key, voice in accounts:
        if not voice:
            print(f"ELEVENLABS_ACCOUNT_{index}: skipped; no voice ID configured.")
            continue
        try:
            remaining = check_exact_quota(len(narration), key)
            selected = (index, key, voice, remaining)
            break
        except Exception as exc:
            print(f"ELEVENLABS_ACCOUNT_{index}_UNAVAILABLE: {exc}")
    if selected is None:
        raise RuntimeError(f"PRODUCTION_PAUSED: none of the {len(accounts)} configured ElevenLabs accounts has a verified sufficient balance. No TTS generation was started.")
    account_number, API_KEY, VOICE_ID, remaining = selected
    print(f"ELEVENLABS_SELECTED_ACCOUNT: {account_number}; remaining_before_generation={remaining}", flush=True)

    payload = json.dumps({
        "text": build_performance_text(narration),
        "model_id": MODEL_ID,
        "apply_text_normalization": "on",
        "voice_settings": {
            "stability": 0.50,
            "similarity_boost": 0.78,
            "style": 0.15,
            "speed": 0.8,
            "use_speaker_boost": True
        }
    }).encode("utf-8")
    url = "https://api.elevenlabs.io/v1/text-to-speech/" + VOICE_ID + "/with-timestamps?output_format=mp3_44100_128"
    result = api_json(url, method="POST", payload=payload)
    if not isinstance(result, dict) or not result.get("audio_base64"):
        raise RuntimeError("ElevenLabs timing endpoint returned no audio; production stopped.")
    alignment = result.get("alignment")
    if not isinstance(alignment, dict):
        raise RuntimeError("ElevenLabs returned audio without character timing data; refusing to create unsynchronized subtitles.")
    chars = alignment.get("characters") or []
    starts = alignment.get("character_start_times_seconds") or []
    ends = alignment.get("character_end_times_seconds") or []
    if not chars or len(chars) != len(starts) or len(chars) != len(ends):
        raise RuntimeError("ElevenLabs character timing arrays are missing or inconsistent.")

    try:
        audio = base64.b64decode(result["audio_base64"], validate=True)
    except (ValueError, TypeError) as exc:
        raise RuntimeError("ElevenLabs returned invalid base64 audio.") from exc
    if len(audio) < 1000:
        raise RuntimeError("ElevenLabs returned an empty or unexpectedly small audio file.")

    output_dir = Path("audio")
    output_dir.mkdir(exist_ok=True)
    output = output_dir / (source.stem + ".mp3")
    output.write_bytes(audio)
    alignment_path = output_dir / (source.stem + "_alignment.json")
    alignment_path.write_text(json.dumps(alignment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"ELEVENLABS_TTS_SUCCESS: {output} ({len(audio)} bytes)", flush=True)
    print(f"ELEVENLABS_CHARACTER_ALIGNMENT_SUCCESS: {len(chars)} characters", flush=True)
    # Preserve every paid generation immediately, before any video assembly step.
    audio_drive = save_temporary_drive_file(output, "audio/mpeg")
    alignment_drive = save_temporary_drive_file(alignment_path, "application/json")
    print("ELEVENLABS_ASSETS_BACKED_UP_TO_GOOGLE_DRIVE", flush=True)
    print(f"VOICEOVER_DRIVE_URL: {audio_drive.get('webViewLink') or 'https://drive.google.com/file/d/' + audio_drive['id'] + '/view'}", flush=True)
    print(f"ALIGNMENT_DRIVE_URL: {alignment_drive.get('webViewLink') or 'https://drive.google.com/file/d/' + alignment_drive['id'] + '/view'}", flush=True)
    print(f"NARRATION_SOURCE: {source}")


if __name__ == "__main__":
    main()

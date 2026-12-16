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
    headers = {
        "xi-api-key": API_KEY,
        "Accept": "application/json",
    }
    if payload is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=payload, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            content_type = response.headers.get("Content-Type", "")
            body = response.read()
            if "json" in content_type.lower():
                return json.loads(body.decode("utf-8"))
            return body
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
    # Remove accidental scene-time labels if the generator ever puts them in spoken text.
    narration = re.sub(
        r"[\(（]?\s*\d{1,2}:\d{2}\s*[-–—]\s*\d{1,2}:\d{2}\s*[\)）]?\s*",
        "",
        narration,
    )
    narration = re.sub(r"\s+", " ", narration).strip()
    narration = narration.replace("يححصلك", "يحصل لك")
    if len(narration) < 100:
        raise ValueError(f"Narration is unexpectedly short ({len(narration)} characters).")
    if re.search(r"[0-9٠-٩۰-۹]", narration):
        raise ValueError("Narration still contains digits after removing scene timestamps; TTS was not started.")
    words = len(narration.split())
    if not 160 <= words <= 220:
        raise ValueError(f"Narration must contain 160-220 spoken words for a <=150-second Short; found {words}.")
    return narration


def check_exact_quota(required_characters: int) -> None:
    data = api_json("https://api.elevenlabs.io/v1/user/subscription")
    if not isinstance(data, dict):
        raise RuntimeError("ElevenLabs returned an invalid subscription response; TTS was not started.")
    status = data.get("status")
    try:
        used = int(data["character_count"])
        limit = int(data["character_limit"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("ElevenLabs subscription response did not include valid character_count/character_limit values; TTS was not started.") from exc
    remaining = max(0, limit - used)
    print(f"ELEVENLABS_EXACT_QUOTA_CHECK: narration={required_characters} characters; remaining={remaining}; limit={limit}; status={status}")
    # Free plans are allowed when the live character balance covers this narration.
    if remaining < required_characters:
        raise RuntimeError(
            f"PRODUCTION_PAUSED: narration needs {required_characters} ElevenLabs characters, "
            f"but only {remaining} remain. TTS was not started and no voice credits were consumed."
        )


def main() -> None:
    if not API_KEY or not VOICE_ID:
        raise RuntimeError("Add ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID as GitHub Actions secrets.")
    today = datetime.now(timezone.utc)
    source = Path("content") / today.strftime("%Y-%m-%d.md")
    if not source.exists():
        candidates = sorted(Path("content").glob("*.md"))
        if not candidates:
            raise FileNotFoundError("No generated content markdown file was found.")
        source = candidates[-1]
    narration = extract_narration(source.read_text(encoding="utf-8"))

    # Check the actual narration length against the live balance immediately before TTS.
    # For eleven_multilingual_v2, character usage is based on submitted text characters.
    check_exact_quota(len(narration))

    payload = json.dumps({
        "text": narration,
        "model_id": MODEL_ID,
        "language_code": "ar",
        "apply_text_normalization": "on",
        "voice_settings": {
            "stability": 0.65,
            "similarity_boost": 0.78,
            "style": 0.0,
            "speed": 1.05,
            "use_speaker_boost": True
        }
    }).encode("utf-8")
    url = "https://api.elevenlabs.io/v1/text-to-speech/" + VOICE_ID + "?output_format=mp3_44100_128"
    audio = api_json(url, method="POST", payload=payload)
    if not isinstance(audio, bytes) or len(audio) < 1000:
        raise RuntimeError("ElevenLabs returned an empty or unexpectedly small audio file.")
    output_dir = Path("audio")
    output_dir.mkdir(exist_ok=True)
    output = output_dir / (source.stem + ".mp3")
    output.write_bytes(audio)
    print(f"ELEVENLABS_TTS_SUCCESS: {output} ({len(audio)} bytes)")
    print(f"NARRATION_SOURCE: {source}")


if __name__ == "__main__":
    main()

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

def extract_narration(markdown: str) -> str:
    match = re.search(r"النص الصوتي\s*:\s*(.*?)\n\s*المشاهد\s*:", markdown, flags=re.DOTALL)
    if not match:
        raise ValueError("Could not find narration between النص الصوتي and المشاهد.")
    narration = match.group(1).strip()
    narration = re.sub(r"^\(النص كاملًا\)\s*", "", narration)
    if len(narration) < 100:
        raise ValueError(f"Narration is unexpectedly short ({len(narration)} characters).")
    return narration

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
    payload = json.dumps({
        "text": narration,
        "model_id": MODEL_ID,
        "voice_settings": {
            "stability": 0.48,
            "similarity_boost": 0.78,
            "style": 0.15,
            "use_speaker_boost": True
        }
    }).encode("utf-8")
    url = "https://api.elevenlabs.io/v1/text-to-speech/" + VOICE_ID + "?output_format=mp3_44100_128"
    request = urllib.request.Request(url, data=payload, headers={
        "xi-api-key": API_KEY,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            audio = response.read()
    except urllib.error.HTTPError as error:
        detail = error.read(1200).decode("utf-8", errors="replace")
        if error.code == 401:
            raise RuntimeError("ElevenLabs authentication failed. Check the API key secret.") from error
        if error.code == 429:
            raise RuntimeError("ElevenLabs quota/rate limit reached. Audio generation paused; no account rotation was attempted.") from error
        raise RuntimeError(f"ElevenLabs API error HTTP {error.code}: {detail}") from error
    if not audio or len(audio) < 1000:
        raise RuntimeError("ElevenLabs returned an empty or unexpectedly small audio file.")
    output_dir = Path("audio")
    output_dir.mkdir(exist_ok=True)
    output = output_dir / (source.stem + ".mp3")
    output.write_bytes(audio)
    print(f"ELEVENLABS_TTS_SUCCESS: {output} ({len(audio)} bytes)")
    print(f"NARRATION_SOURCE: {source}")

if __name__ == "__main__":
    main()

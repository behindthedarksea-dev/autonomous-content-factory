import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

def main():
    endpoint = os.environ.get("IMAGE_WORKER_URL", "").strip().rstrip("/")
    key = os.environ.get("MCP_API_KEY", "").strip()
    audio_id = os.environ.get("RESUME_AUDIO_FILE_ID", "").strip()
    alignment_id = os.environ.get("RESUME_ALIGNMENT_FILE_ID", "").strip()
    if not endpoint.startswith("https://") or not key or not audio_id or not alignment_id:
        raise RuntimeError("Google Drive restore requires Worker URL, MCP key, audio file ID, and alignment file ID.")
    dated = sorted(p for p in Path("content").glob("*.md") if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.md", p.name))
    if not dated:
        raise FileNotFoundError("No dated story package found.")
    stem = dated[-1].stem
    out = Path("audio")
    out.mkdir(exist_ok=True)
    for file_id, path in [
        (audio_id, out / f"{stem}.mp3"),
        (alignment_id, out / f"{stem}_alignment.json"),
    ]:
        url = endpoint + "/drive/download?file_id=" + urllib.parse.quote(file_id, safe="")
        request = urllib.request.Request(
            url,
            headers={"Authorization": "Bearer " + key, "User-Agent": "BehindTheDarkSea-ContentFactory/2.2"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=240) as response:
                data = response.read(100 * 1024 * 1024 + 1)
        except urllib.error.HTTPError as error:
            detail = error.read(1000).decode("utf-8", errors="replace")
            raise RuntimeError(f"Drive restore failed for {path.name}: HTTP {error.code}: {detail}") from error
        if not data or len(data) > 100 * 1024 * 1024:
            raise RuntimeError(f"Invalid restored asset: {path.name}")
        path.write_bytes(data)
        print(f"RESTORED_FROM_DRIVE: {path.name} ({len(data)} bytes)")
    json.loads((out / f"{stem}_alignment.json").read_text(encoding="utf-8"))
    print("AUDIO_AND_ALIGNMENT_RESTORED_SUCCESS")

if __name__ == "__main__":
    main()

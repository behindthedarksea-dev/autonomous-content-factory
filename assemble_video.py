import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
import unicodedata
from pathlib import Path

CONTENT_DIR = Path("content")
IMAGE_DIR = Path("video_assets/images")
AUDIO_DIR = Path("audio")
OUTPUT_DIR = Path("video")


def latest_content():
    files = sorted(p for p in CONTENT_DIR.glob("*.md") if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.md", p.name))
    if not files:
        raise FileNotFoundError("No dated content package found.")
    return files[-1]


def extract_narration(markdown):
    match = re.search(r"النص الصوتي\s*:\s*(.*?)\n\s*المشاهد\s*:", markdown, flags=re.DOTALL)
    if not match:
        raise ValueError("Narration section was not found.")
    text = re.sub(r"^\(النص كاملًا\)\s*", "", match.group(1)).strip()
    text = re.sub(
        r"[\(（]?\s*\d{1,2}:\d{2}\s*[-–—]\s*\d{1,2}:\d{2}\s*[\)）]?\s*",
        "",
        text,
    )
    text = re.sub(r"\s+", " ", text).strip()
    text = text.replace("يححصلك", "يحصل لك")
    if len(text) < 100:
        raise ValueError("Narration is too short.")
    if re.search(r"[0-9٠-٩۰-۹]", text):
        raise ValueError("Narration contains digits; refusing to use timecodes/numerals as spoken text.")
    if not 225 <= len(text.split()) <= 230:
        raise ValueError(f"Narration must contain 225-230 words for 1.0x voiceover; found {len(text.split())}.")
    return text



def extract_scene_intervals(markdown):
    lines = markdown.lstrip("\ufeff").splitlines()
    intervals = []
    for line in lines:
        match = re.match(r"^\s*المشهد\s*(\d+)\s*\((\d{2}):(\d{2})-(\d{2}):(\d{2})\)\s*:", line)
        if match:
            number, sh, sm, eh, em = map(int, match.groups())
            start = sh * 60 + sm
            end = eh * 60 + em
            intervals.append((number, start, end))
    expected = list(range(1, 8))
    if [item[0] for item in intervals] != expected:
        raise RuntimeError(f"Expected seven timed story scenes 1-7; found {[item[0] for item in intervals]}")
    if intervals[0][1] != 0 or intervals[-1][2] != 150:
        raise RuntimeError("Seven scene timings must cover the full 00:00-02:30 story.")
    for previous, current in zip(intervals, intervals[1:]):
        if previous[2] != current[1]:
            raise RuntimeError("Scene timings must be consecutive with no gaps or overlaps.")
    return [(start, end) for _, start, end in intervals]


def ffprobe_duration(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True, capture_output=True, text=True,
    )
    duration = float(result.stdout.strip())
    if duration <= 0:
        raise RuntimeError("Voiceover duration is invalid.")
    return duration


def validate_scene_image(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    )
    streams = json.loads(result.stdout).get("streams") or []
    if not streams:
        raise RuntimeError(f"Scene image has no readable video stream: {path}")
    dimensions = (int(streams[0]["width"]), int(streams[0]["height"]))
    if dimensions != (720, 1600):
        raise RuntimeError(
            f"Scene image {path} is {dimensions[0]}x{dimensions[1]}; "
            "expected exact 9:20 dimensions 720x1600. Re-run image normalization."
        )


def dark_voice_filter():
    # Slightly reduce the heavy rasp while retaining a calm mysterious tone.
    # Compensate tempo so the processed voice stays synchronized with captions.
    pitch_ratio = 0.92
    tempo_compensation = 1.0 / pitch_ratio
    return (
        f"asetrate=44100*{pitch_ratio},aresample=44100,"
        f"atempo={tempo_compensation:.8f},"
        "bass=g=0.8:f=110,"
        "equalizer=f=260:t=q:w=1:g=-0.4,"
        "equalizer=f=3000:t=q:w=1:g=-0.8,"
        "equalizer=f=7600:t=q:w=1:g=1.0,"
        "treble=g=-0.8:f=3900,"
        "acompressor=threshold=-23dB:ratio=2.2:attack=18:release=240:makeup=1.7"
    )


def srt_timestamp(seconds):
    milliseconds = int(round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{millis:03}"


def write_subtitles(narration, alignment, duration, path):
    aligned_chars = alignment.get("characters") or []
    starts = alignment.get("character_start_times_seconds") or []
    ends = alignment.get("character_end_times_seconds") or []
    if not aligned_chars or len(aligned_chars) != len(starts) or len(aligned_chars) != len(ends):
        raise RuntimeError("Character-level timing data is missing or inconsistent.")
    aligned_text = "".join(aligned_chars)

    # Find quoted dialogue spans. A complete spoken line inside quotation marks
    # is displayed as one standalone caption, separate from the narrator's words.
    quote_spans = [
        (match.start(), match.end())
        for match in re.finditer(r"«.*?»|“.*?”|\".*?\"|「.*?」", narration)
    ]

    timed_words = []
    cursor = 0
    for match in re.finditer(r"\S+", narration):
        word = match.group(0)
        index = aligned_text.find(word, cursor)
        if index < 0:
            raise RuntimeError(f"Could not match spoken word to ElevenLabs timing data: {word!r}")
        last = index + len(word) - 1
        start_time = float(starts[index])
        end_time = float(ends[last])
        if end_time <= start_time or start_time < 0 or end_time > duration + 1.0:
            raise RuntimeError(f"Invalid timing for subtitle word: {word!r}")
        in_dialogue = any(a <= match.start() < b for a, b in quote_spans)
        timed_words.append((word, start_time, end_time, in_dialogue))
        cursor = last + 1

    # Narration is captioned one word at a time. Consecutive words inside a
    # quoted dialogue span are kept together as a standalone spoken line.
    groups = []
    for item in timed_words:
        if item[3] and groups and groups[-1][0][3]:
            groups[-1].append(item)
        else:
            groups.append([item])

    blocks = []
    for group in groups:
        chunk = " ".join(item[0] for item in group)
        # Keep diacritics in TTS/alignment, but hide them in viewer captions.
        chunk = "".join(char for char in chunk if unicodedata.category(char)[0] != "M")
        chunk = re.sub(r"\s+", " ", chunk).strip()
        if not chunk:
            continue
        start_time = max(0.0, group[0][1])
        end_time = min(duration, group[-1][2])
        blocks.append(f"{len(blocks) + 1}\n{srt_timestamp(start_time)} --> {srt_timestamp(end_time)}\n{chunk}")
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")

def upload_video(path):
    endpoint = os.environ.get("IMAGE_WORKER_URL", "").strip()
    key = os.environ.get("MCP_API_KEY", "").strip()
    if not endpoint.startswith("https://") or not key:
        raise RuntimeError("Worker URL or MCP_API_KEY is missing.")
    size = path.stat().st_size
    if size <= 0 or size > 100 * 1024 * 1024:
        raise RuntimeError(f"MP4 size {size} bytes exceeds the upload limit.")
    request = urllib.request.Request(
        endpoint.rstrip("/") + "/drive/upload",
        data=path.read_bytes(),
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "video/mp4",
            "Content-Length": str(size),
            "X-File-Name": path.name,
            "User-Agent": "BehindTheDarkSea-Video-Assembler/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=240) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read(1000).decode("utf-8", errors="replace")
        raise RuntimeError(f"Google Drive upload failed (HTTP {error.code}): {detail}") from error
    if not result.get("uploaded") or not result.get("id"):
        raise RuntimeError("Drive did not confirm the MP4 upload.")
    return result


# Subtitle margins are expressed in libass script units, not output pixels.
def main():
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("FFmpeg and FFprobe are not installed.")
    source = latest_content()
    narration = extract_narration(source.read_text(encoding="utf-8"))
    audio = AUDIO_DIR / f"{source.stem}.mp3"
    if not audio.exists():
        raise FileNotFoundError(f"Voiceover is missing: {audio}")
    images = [IMAGE_DIR / f"scene_{i:02d}.png" for i in range(1, 8)]
    missing = [str(path) for path in images if not path.exists()]
    if missing:
        raise FileNotFoundError("Missing scene images: " + ", ".join(missing))
    for image in images:
        validate_scene_image(image)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    duration = ffprobe_duration(audio)
    if duration < 148.0 or duration > 150.0:
        raise RuntimeError(
            f"PRODUCTION_PAUSED: ElevenLabs voiceover is {duration:.2f}s; it must be between 148 and 150 seconds to preserve the 2:30 target. "
            "The video was not assembled or uploaded; adjust the narration before retrying."
        )
    intervals = extract_scene_intervals(source.read_text(encoding="utf-8"))
    # Fit the seven story scenes to the actual narration duration instead of
    # leaving the final scene after the voice has already ended.
    timeline_scale = duration / 150.0
    end_hold = min(2.0, max(0.0, 150.0 - duration))
    scene_durations = [(end - start) * timeline_scale for start, end in intervals]
    scene_durations[-1] += end_hold
    final_target_duration = duration + end_hold
    alignment_path = AUDIO_DIR / f"{source.stem}_alignment.json"
    if not alignment_path.exists():
        raise FileNotFoundError(f"ElevenLabs character timing data is missing: {alignment_path}")
    alignment = json.loads(alignment_path.read_text(encoding="utf-8"))
    subtitles = OUTPUT_DIR / f"{source.stem}.srt"
    write_subtitles(narration, alignment, duration, subtitles)
    output = OUTPUT_DIR / f"BehindTheDarkSea_{source.stem}.mp4"

    command = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for image, scene_duration in zip(images, scene_durations):
        command += ["-loop", "1", "-framerate", "30", "-t", f"{scene_duration:.4f}", "-i", str(image)]
    filters = []
    for i, scene_duration in enumerate(scene_durations):
        fade_out = ""
        if i < len(scene_durations) - 1:
            fade_start = max(0.0, scene_duration - 0.35)
            fade_out = f",fade=t=out:st={fade_start:.4f}:d=0.35"
        # Source images are validated as exact 9:20 (720x1600), so resize
        # directly to the 1080x2400 canvas without cropping or empty bands.
        fade_in = ",fade=t=in:st=0:d=0.55"
        filters.append(
            f"[{i}:v]scale=1080:2400,setsar=1,fps=30,format=yuv420p{fade_in}{fade_out}[v{i}]"
        )
    filters.append("".join(f"[v{i}]" for i in range(7)) + "concat=n=7:v=1:a=0[base]")
    # Apply the channel's navy/black identity after image generation, in post.
    filters.append(
        "[base]colorbalance=rs=-0.02:gs=-0.01:bs=0.10:"
        "rm=-0.015:gm=0:bm=0.055:rh=0:gh=0:bh=0.01,"
        "eq=contrast=1.06:saturation=0.92[graded]"
    )
    filters.append(
        f"[graded]subtitles={subtitles.as_posix()}:"
        "force_style='FontName=Noto Naskh Arabic,FontSize=30,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=75'[vout]"
    )
    # Create a standalone deep-voice MP3 while preserving the original TTS file.
    processed_audio = AUDIO_DIR / f"{source.stem}_deep_voice.mp3"
    audio_filter = dark_voice_filter()
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(audio),
         "-af", audio_filter, "-c:a", "libmp3lame", "-q:a", "2", str(processed_audio)],
        check=True,
    )
    if not processed_audio.exists() or processed_audio.stat().st_size < 1000:
        raise RuntimeError("Deep-voice MP3 was not created correctly.")
    processed_duration = ffprobe_duration(processed_audio)
    if abs(processed_duration - duration) > 0.15:
        processed_audio.unlink(missing_ok=True)
        raise RuntimeError(
            f"DEEP_VOICE_DURATION_CHECK_FAILED: source={duration:.3f}s, processed={processed_duration:.3f}s. "
            "Video assembly stopped to protect subtitle synchronization."
        )
    print(f"DEEP_VOICE_AUDIO_SUCCESS: {processed_audio}; duration={processed_duration:.3f}s", flush=True)

    command += [
        "-i", str(processed_audio), "-filter_complex", ";".join(filters),
        "-map", "[vout]", "-map", "7:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-pix_fmt", "yuv420p", "-r", "30", "-s", "1080x2400",
        "-c:a", "aac", "-b:a", "192k", "-af", "apad=pad_dur=1", "-t", f"{final_target_duration:.3f}",
        "-movflags", "+faststart", str(output),
    ]
    subprocess.run(command, check=True)
    if not output.exists() or output.stat().st_size < 100_000:
        raise RuntimeError("FFmpeg did not create a valid MP4.")
    final_duration = ffprobe_duration(output)
    if abs(final_duration - final_target_duration) > 0.15:
        output.unlink(missing_ok=True)
        raise RuntimeError(
            f"FINAL_DURATION_CHECK_FAILED: MP4 is {final_duration:.2f}s; expected {final_target_duration:.2f}s. "
            "The video was deleted locally and was not uploaded."
        )
    drive = upload_video(output)
    manifest = {
        "source_content": str(source),
        "voiceover_original": str(audio),
        "voiceover_deep_processed": str(processed_audio),
        "voiceover_original_duration_seconds": round(duration, 3),
        "voiceover_deep_duration_seconds": round(processed_duration, 3),
        "scene_images": [str(p) for p in images],
        "scene_intervals_source_seconds": [{"start": start, "end": end} for start, end in intervals],
        "scene_durations_audio_seconds": [round(value, 3) for value in scene_durations],
        "scene_transition": "0.55-second fade-in for every scene and 0.35-second fade-out at scene boundaries",
        "scene_timing": "Seven scene intervals are proportionally mapped to actual narration duration, with up to one second of final visual hold.",
        "subtitle_timing": "ElevenLabs character-level alignment displayed one word at a time; quoted dialogue remains grouped; Arabic diacritics hidden in displayed captions only",
        "subtitle_position": "Placed in the lower safe area of the 9:20 master using a scaled libass margin (75 script units), remaining visible in the 9:16-compatible viewport.",
        "image_framing": "9:20 master 1080x2400 from 720x1600 images. Agnes 9:16 source is center-cropped horizontally to 9:20; critical content stays within central width and upper 80 percent so a bottom-only 20 percent crop can produce a 9:16 viewport.",
        "color_grading": "Post-production FFmpeg color grade: near-black shadows with restrained deep-navy shadow/midtone tint, muted saturation and controlled highlights; no ocean objects are generated for branding.",
        "subtitles": str(subtitles),
        "video": str(output),
        "duration_seconds": round(final_duration, 2),
        "video_size_bytes": output.stat().st_size,
        "drive_file_id": drive["id"],
        "drive_url": drive.get("webViewLink") or f"https://drive.google.com/file/d/{drive['id']}/view",
    }
    manifest_path = OUTPUT_DIR / f"{source.stem}_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("VIDEO_ASSEMBLY_SUCCESS")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

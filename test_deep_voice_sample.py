import os
import subprocess
from pathlib import Path

FILE_ID = os.getenv("DRIVE_FILE_ID", "").strip()
if not FILE_ID:
    raise RuntimeError("DRIVE_FILE_ID is required.")

source = Path("audio_sample_original.mp3")
output = Path("audio_sample_deep_voice.mp3")
deeper_output = Path("audio_sample_deeper_whisper.mp3")

# Download the user-shared Drive file. The Drive file must be shared as
# "Anyone with the link – Viewer" for this unauthenticated download method.
subprocess.run(
    ["gdown", f"https://drive.google.com/uc?id={FILE_ID}", "-O", str(source), "--fuzzy"],
    check=True,
)
if not source.exists() or source.stat().st_size < 1000:
    raise RuntimeError("Drive download failed or returned an empty file.")

audio_filter = (
    "asetrate=44100*0.88,aresample=44100,"
    "atempo=1.13636364,"
    "bass=g=1.5:f=110,"
    "equalizer=f=280:t=q:w=1:g=-1.0,"
    "equalizer=f=3200:t=q:w=1:g=-1.5,"
    "equalizer=f=7600:t=q:w=1:g=1.8,"
    "treble=g=-1.5:f=4200,"
    "acompressor=threshold=-22dB:ratio=2:attack=18:release=220:makeup=1.5"
)
subprocess.run(
    [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(source), "-vn", "-af", audio_filter,
        "-codec:a", "libmp3lame", "-b:a", "192k", str(output),
    ],
    check=True,
)
if not output.exists() or output.stat().st_size < 1000:
    raise RuntimeError("FFmpeg did not create a valid processed MP3.")

probe = subprocess.run(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration",
     "-of", "default=noprint_wrappers=1:nokey=1", str(output)],
    check=True, capture_output=True, text=True,
)

print(f"VOICE_SAMPLE_READY: {output} ({float(probe.stdout.strip()):.2f}s)")

# A clearly deeper, darker comparison version made from the same downloaded MP3.
deeper_filter = (
    "asetrate=44100*0.82,aresample=44100,"
    "atempo=1.21951220,"
    "bass=g=2.0:f=105,"
    "equalizer=f=260:t=q:w=1:g=-1.2,"
    "equalizer=f=3000:t=q:w=1:g=-2.0,"
    "equalizer=f=7600:t=q:w=1:g=2.0,"
    "treble=g=-2.0:f=3900,"
    "acompressor=threshold=-23dB:ratio=2.2:attack=18:release=240:makeup=1.7"
)
subprocess.run(
    [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(source), "-vn", "-af", deeper_filter,
        "-codec:a", "libmp3lame", "-b:a", "192k", str(deeper_output),
    ],
    check=True,
)
if not deeper_output.exists() or deeper_output.stat().st_size < 1000:
    raise RuntimeError("FFmpeg did not create a valid deeper whisper MP3.")
deeper_probe = subprocess.run(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration",
     "-of", "default=noprint_wrappers=1:nokey=1", str(deeper_output)],
    check=True, capture_output=True, text=True,
)
print(f"DEEPER_WHISPER_READY: {deeper_output} ({float(deeper_probe.stdout.strip()):.2f}s)")


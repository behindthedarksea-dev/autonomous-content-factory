import json
import os
import sys
import urllib.error
import urllib.request

STABILITY_MIN_CREDITS = float(os.getenv("STABILITY_MIN_CREDITS", "8"))
# Before the story exists, verify that ElevenLabs has usable characters.
# The exact narration-length comparison happens after generation and immediately before TTS.
ELEVENLABS_MIN_REMAINING_CHARS = int(os.getenv("ELEVENLABS_MIN_REMAINING_CHARS", "1"))


def get_json(url, headers, service):
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read(1000).decode("utf-8", errors="replace")
        if exc.code == 401:
            raise RuntimeError(f"{service}: API key is invalid or unauthorized (HTTP 401).") from exc
        raise RuntimeError(f"{service}: balance check failed with HTTP {exc.code}: {detail}") from exc
    except Exception as exc:
        raise RuntimeError(f"{service}: balance check could not be completed: {exc}") from exc


def check_stability():
    key = os.getenv("STABILITY_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Stable Audio: STABILITY_API_KEY secret is missing.")
    data = get_json(
        "https://api.stability.ai/v1/user/balance",
        {"Authorization": f"Bearer {key}", "Accept": "application/json"},
        "Stable Audio",
    )
    credits = float(data.get("credits", -1))
    if credits < 0:
        raise RuntimeError("Stable Audio: balance response did not contain a valid credits value.")
    print(f"STABLE_AUDIO_CREDITS: {credits:.2f}")
    if credits < STABILITY_MIN_CREDITS:
        raise RuntimeError(
            f"PAUSED: Stable Audio has {credits:.2f} credits; at least "
            f"{STABILITY_MIN_CREDITS:.2f} are required for one intro generation."
        )


def check_elevenlabs():
    accounts = []
    for index in range(1, 7):
        suffix = "" if index == 1 else f"_{index}"
        key = os.getenv("ELEVENLABS_API_KEY" + suffix, "").strip()
        if key:
            accounts.append((index, key))
    if not accounts:
        raise RuntimeError("ElevenLabs: add ELEVENLABS_API_KEY (and optional _2 through _6) GitHub secrets.")
    eligible = []
    for index, key in accounts:
        try:
            data = get_json(
                "https://api.elevenlabs.io/v1/user/subscription",
                {"xi-api-key": key, "Accept": "application/json"},
                f"ElevenLabs account {index}",
            )
            used = int(data.get("character_count", 0))
            limit = int(data.get("character_limit", 0))
            remaining = max(0, limit - used)
            print(f"ELEVENLABS_ACCOUNT_{index}: {remaining} characters remaining of {limit}; status={data.get('status', 'unknown')}")
            if remaining >= ELEVENLABS_MIN_REMAINING_CHARS:
                eligible.append(index)
        except Exception as exc:
            print(f"ELEVENLABS_ACCOUNT_{index}_CHECK_FAILED: {exc}")
    if not eligible:
        raise RuntimeError("PAUSED: no configured ElevenLabs account has a verified usable character balance.")
    print("ELEVENLABS_ELIGIBLE_ACCOUNTS: " + ", ".join(map(str, eligible)))


def main():
    print("PRE-FLIGHT: checking available audio balances before story generation.")
    errors = []
    for check in (check_elevenlabs, check_stability):
        try:
            check()
        except Exception as exc:
            errors.append(str(exc))
            print(f"CHECK_FAILED: {exc}")
    if errors:
        print("PRODUCTION_PAUSED: resolve the account/credit issue, then rerun the workflow.")
        sys.exit(2)
    print("PRE-FLIGHT PASSED: ElevenLabs has usable characters and Stable Audio has enough credits.")


if __name__ == "__main__":
    main()

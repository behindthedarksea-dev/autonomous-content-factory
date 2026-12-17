import re

SCENE_TIMES = {
    1: "00:00-00:21",
    2: "00:21-00:43",
    3: "00:43-01:04",
    4: "01:04-01:26",
    5: "01:26-01:47",
    6: "01:47-02:09",
    7: "02:09-02:30",
}

ORDINALS = {
    "الأول": 1, "الاول": 1, "الأولى": 1, "الاولى": 1,
    "الثاني": 2, "الثانية": 2,
    "الثالث": 3, "الثالثة": 3,
    "الرابع": 4, "الرابعة": 4,
    "الخامس": 5, "الخامسة": 5,
    "السادس": 6, "السادسة": 6,
    "السابع": 7, "السابعة": 7,
}

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def normalize_scene_headings(text):
    """Normalize Arabic ordinal/Arabic-digit scene labels to the timed numeric format."""
    normalized = text.translate(ARABIC_DIGITS)
    ordinal_pattern = re.compile(
        r"^(\\s*المشهد\\s+)(الأول|الاول|الأولى|الاولى|الثاني|الثانية|الثالث|الثالثة|الرابع|الرابعة|الخامس|الخامسة|السادس|السادسة|السابع|السابعة)(?=\\s|\\(|:)",
        re.MULTILINE,
    )
    normalized = ordinal_pattern.sub(
        lambda match: match.group(1) + str(ORDINALS[match.group(2)]),
        normalized,
    )

    def add_time(match):
        number = int(match.group(1))
        rest = match.group(2)
        if number not in SCENE_TIMES or re.match(r"\\s*\\(", rest):
            return match.group(0)
        return f"المشهد {number} ({SCENE_TIMES[number]}):"

    normalized = re.sub(
        r"^\\s*المشهد\\s*(\\d+)\\s*:(.*)$",
        lambda match: add_time(match),
        normalized,
        flags=re.MULTILINE,
    )
    return normalized

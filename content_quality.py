import re
import unicodedata


def strip_arabic_marks(text):
    return "".join(
        char for char in unicodedata.normalize("NFD", text)
        if unicodedata.category(char) != "Mn"
    )


def has_unanchored_countdown(narration):
    """Reject a last-second countdown twist unless the countdown was established first."""
    narration = strip_arabic_marks(narration)
    reveal_patterns = [
        r"الثواني\s+المتبقية",
        r"عدد\s+الثواني",
        r"الوقت\s+المتبقي",
        r"قبل\s+ان\s+تبتلع",
    ]
    setup_pattern = r"(?:بدا|انطلق|ظهر|شاهد|لاحظ).{0,55}(?:العد\s+التنازلي|مؤقت|عداد\s+تنازلي|ساعة\s+رقمية)"
    reveal_positions = [
        match.start()
        for pattern in reveal_patterns
        for match in re.finditer(pattern, narration)
    ]
    if not reveal_positions:
        return False
    first_reveal = min(reveal_positions)
    return not re.search(setup_pattern, narration[:first_reveal])


def find_story_logic_issues(narration):
    issues = []
    plain = strip_arabic_marks(narration)
    if has_unanchored_countdown(plain):
        issues.append("A countdown/remaining-time twist appears without an earlier countdown setup.")
    if re.search(r"ستر(?:ة|ات) النجاة", plain) and re.search(r"مما يعني انهم لم يحتاجوا لها", plain):
        issues.append("The narration incorrectly infers that unused life jackets mean they were unnecessary.")
    awkward_phrases = [
        "عرار معركة",
        "توفي هناك لابدي الدهور",
        "الزمن نفسه قد توفي",
        "بشكل معيب",
        "الثانية والثلاثين دقيقة",
        "الرابعة والثلاثين دقيقة",
        "أباقق طعام",
        "غروق الكسفة البحرية",
        "قعادة المعدن السفلي",
        "قِعَادَةُ الْمَعْدِنِ السُّفْلِيَّةُ",
    ]
    for phrase in awkward_phrases:
        if phrase in plain:
            issues.append(f"Suspicious or illogical Arabic phrasing: {phrase}")
    return issues


def find_screen_text_typos(content):
    plain = strip_arabic_marks(content)
    screen_lines = re.findall(r"نص الشاشة\s*:\s*([^\n]+)", plain)
    known_typos = ("الشاطع", "اضوار", "هاذا", "اللذي", "الزمنه")
    return [typo for line in screen_lines for typo in known_typos if typo in line]

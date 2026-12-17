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


def has_complete_logic_audit(content, narration):
    """Require three verbatim clues and a stated solution in a separate audit."""
    plain_content = strip_arabic_marks(content)
    plain_narration = strip_arabic_marks(narration)
    section = re.search(
        r"مخطط الحل للمراجعة فقط\s*:\s*(.*?)\n\s*النص الصوتي\s*:",
        plain_content,
        flags=re.DOTALL,
    )
    if not section:
        return False, ["Missing internal logic-audit section before narration."]
    audit = section.group(1)
    required = [
        r"الإجابة النهائية\s*:\s*([^\n]+)",
        r"الدليل الأول[^\n]*:\s*([^\n]+)",
        r"الدليل الثاني[^\n]*:\s*([^\n]+)",
        r"الدليل الثالث[^\n]*:\s*([^\n]+)",
    ]
    values = []
    for pattern in required:
        match = re.search(pattern, audit)
        if not match or not match.group(1).strip():
            return False, ["Logic audit must state one answer and quote all three clues."]
        values.append(match.group(1).strip().strip('"“”«»'))
    answer, *clues = values
    if len(answer.split()) < 2:
        return False, ["The final answer in the logic audit is too vague."]
    for index, clue in enumerate(clues, start=1):
        if len(clue.split()) < 4:
            return False, [f"Clue {index} must be a meaningful phrase of at least four words."]
        if clue not in plain_narration:
            return False, [f"Clue {index} is not quoted verbatim from the spoken narration."]
    return True, []

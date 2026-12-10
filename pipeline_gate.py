import glob
import json
import os
import re
import sys

REQUIRED = [
    "العنوان:", "نوع المحتوى:", "هدف التفاعل:", "فكرة الفيديو:",
    "الخطاف", "النص الصوتي:", "المشاهد:", "لحظة التفاعل:",
    "الحل أو الكشف النهائي:", "الموسيقى:", "وصف المنشور:",
    "تعليق مثبت مقترح:", "دعوة المتابعة:", "الهاشتاجات:", "المصادر:"
]

def validate_content(content):
    errors = []
    for label in REQUIRED:
        if label not in content:
            errors.append(f"قسم أساسي مفقود: {label}")
    if len(content.strip()) < 900:
        errors.append("الحزمة قصيرة جدًا ولا تحتوي تفاصيل إنتاج كافية.")
    voice = re.search(r"(?ms)^النص الصوتي:\s*(.*?)(?=^المشاهد:)", content)
    if not voice or len(re.findall(r"\S+", voice.group(1))) < 75:
        errors.append("النص الصوتي قصير جدًا؛ المطلوب نص مناسب لفيديو 40-60 ثانية.")
    if len(re.findall(r"(?m)^المشهد\s+\d+\s*:", content)) < 5:
        errors.append("يجب توفير 5 مشاهد إنتاجية على الأقل.")
    for field in ["التوقيت:", "الوصف البصري:", "Leonardo image prompt:", "النص على الشاشة:", "الصوت والمؤثرات:"]:
        if content.count(field) < 5:
            errors.append(f"تفاصيل المشاهد غير مكتملة: {field}")
    kind = re.search(r"(?m)^نوع المحتوى:\s*(.+)$", content)
    kind_text = kind.group(1).strip() if kind else ""
    if re.search(r"خيالي|تحقيق تفاعلي", kind_text, re.I):
        fiction_notice = re.search(r"هذا\s+(?:سيناريو|تحقيق|قصة)\s+خيالي|هذه\s+قصة\s+خيالية|عمل\s+خيالي", content, re.I)
        if not fiction_notice:
            errors.append("يجب أن يذكر النص بوضوح أن القصة/التحقيق خيالي وليس واقعة حقيقية.")
    if re.search(r"لغز|اختبار|اكتشف الخطأ", kind_text, re.I):
        reveal = re.search(r"(?ms)^الحل أو الكشف النهائي:\s*(.*?)(?=^الموسيقى:)", content)
        if not reveal or len(reveal.group(1).strip()) < 25:
            errors.append("اللغز أو الاختبار يحتاج حلًا وتفسيرًا واضحين في قسم الكشف النهائي.")
    if not re.search(r"(?m)^دعوة المتابعة:[ \t]*\S[^\n]*$", content):
        errors.append("دعوة متابعة محددة مفقودة.")
    tags = re.search(r"(?m)^الهاشتاجات:\s*(.+)$", content)
    if not tags or len(re.findall(r"#\w+", tags.group(1))) < 3:
        errors.append("أضف ثلاثة هاشتاجات مناسبة على الأقل.")
    return errors

def validate_report(content_path, report):
    if not isinstance(report, dict):
        return ["تقرير المراجعة ليس كائن JSON صالحًا."]
    if report.get("content_file") != content_path:
        return ["تقرير المراجعة لا يخص أحدث ملف محتوى."]
    if report.get("mode") != "creative_quality_review":
        return ["نوع تقرير المراجعة غير صحيح."]
    return []

def main():
    content_files = [p for p in glob.glob("content/*.md")
                     if not os.path.basename(p).startswith("verification_report_")]
    reports = glob.glob("content/verification_report_*.json")
    if not content_files or not reports:
        print("GATE FAILED: ملف المحتوى أو تقرير المراجعة غير موجود.")
        return 1
    content_path = max(content_files, key=os.path.getmtime)
    report_path = max(reports, key=os.path.getmtime)
    try:
        with open(content_path, encoding="utf-8") as handle:
            content = handle.read()
        with open(report_path, encoding="utf-8") as handle:
            report = json.load(handle)
    except (OSError, json.JSONDecodeError) as error:
        print(f"GATE FAILED: {error}")
        return 1
    errors = validate_content(content) + validate_report(content_path, report)
    if errors:
        print("CONTENT APPROVAL: REJECTED")
        for error in errors:
            print("-", error)
        return 1
    print("CONTENT APPROVAL: PASSED")
    print("CONTENT:", content_path)
    print("QUALITY CHECKS: structure, retention package, scenes, CTA, reveal")
    return 0

if __name__ == "__main__":
    sys.exit(main())

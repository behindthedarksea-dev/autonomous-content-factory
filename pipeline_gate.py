import glob
import hashlib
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
SCENE_FIELDS = ["التوقيت:", "الوصف البصري:", "Leonardo image prompt:", "النص على الشاشة:", "الصوت والمؤثرات:"]

def section(content, start, end=None):
    match = re.search(r"(?ms)^" + re.escape(start) + r"\\s*(.*?)(?=^" + re.escape(end) + r"|\\Z)", content) if end else re.search(r"(?ms)^" + re.escape(start) + r"\\s*(.*)\\Z", content)
    return match.group(1).strip() if match else ""

def validate_content(content):
    errors = []
    for label in REQUIRED:
        if not re.search(r"(?m)^" + re.escape(label), content):
            errors.append(f"قسم أساسي مفقود: {label}")
    if len(content.strip()) < 900:
        errors.append("الحزمة قصيرة جدًا ولا تحتوي تفاصيل إنتاج كافية.")

    voice = section(content, "النص الصوتي:", "المشاهد:")
    words = re.findall(r"[^\\W_]+", voice, re.UNICODE)
    if len(words) < 75 or len(words) > 190:
        errors.append(f"طول النص الصوتي غير مناسب: {len(words)} كلمة؛ المطلوب تقريبًا 75-190 كلمة.")
    if re.search(r"مركز\\s+مركزة|لن\\s+تصدق", voice):
        errors.append("النص الصوتي يحتوي تركيبًا لغويًا متضاربًا أو افتتاحية مستهلكة؛ راجعه.")

    scenes = list(re.finditer(r"(?m)^المشهد\\s+(\\d+)\\s*:", content))
    if len(scenes) < 5 or len(scenes) > 7:
        errors.append("يجب توفير 5 إلى 7 مشاهد بالضبط.")
    expected = 1
    for i, match in enumerate(scenes):
        number = int(match.group(1))
        if number != expected:
            errors.append("ترقيم المشاهد يجب أن يكون متسلسلًا من 1 دون تكرار أو فجوات.")
            break
        expected += 1
        end = scenes[i + 1].start() if i + 1 < len(scenes) else content.find("لحظة التفاعل:", match.end())
        block = content[match.start():end if end >= 0 else len(content)]
        for field in SCENE_FIELDS:
            found = re.search(r"(?m)^" + re.escape(field) + r"\\s*(.+)$", block)
            if not found or len(found.group(1).strip()) < 5:
                errors.append(f"المشهد {number}: حقل {field} فارغ أو ناقص.")
        timing = re.search(r"(?m)^التوقيت:\\s*(\\d{1,2}):(\\d{2})\\s*[-–]\\s*(\\d{1,2}):(\\d{2})", block)
        if not timing:
            errors.append(f"المشهد {number}: التوقيت يجب أن يكون بصيغة MM:SS - MM:SS.")
        else:
            start_sec = int(timing.group(1)) * 60 + int(timing.group(2))
            end_sec = int(timing.group(3)) * 60 + int(timing.group(4))
            if end_sec <= start_sec or end_sec > 90:
                errors.append(f"المشهد {number}: نطاق التوقيت غير منطقي أو يتجاوز 90 ثانية.")

    kind = re.search(r"(?m)^نوع المحتوى:\\s*(.+)$", content)
    kind_text = kind.group(1).strip() if kind else ""
    fiction = bool(re.search(r"خيالي|تحقيق تفاعلي", kind_text, re.I))
    if fiction and not re.search(r"هذا\\s+(?:سيناريو|تحقيق|قصة)\\s+خيالي|هذه\\s+قصة\\s+خيالية|عمل\\s+خيالي|قصة\\s+خيالية", content, re.I):
        errors.append("يجب التصريح بوضوح أن القصة/التحقيق خيالي وليس واقعة حقيقية.")

    reveal = section(content, "الحل أو الكشف النهائي:", "الموسيقى:")
    if len(reveal) < 35:
        errors.append("قسم الحل أو الكشف النهائي يحتاج شرحًا فعليًا وليس عنوانًا أو جملة عامة.")
    if re.search(r"لغز|اختبار|اكتشف الخطأ|خدعة", kind_text, re.I) and len(reveal.split()) < 8:
        errors.append("التحدي يحتاج كشفًا يشرح سبب الإجابة أو طريقة التجربة.")

    for label in ["الموسيقى:", "وصف المنشور:", "تعليق مثبت مقترح:", "دعوة المتابعة:", "الهاشتاجات:", "المصادر:"]:
        value = section(content, label, REQUIRED[REQUIRED.index(label) + 1] if REQUIRED.index(label) + 1 < len(REQUIRED) else None)
        if len(value) < 8:
            errors.append(f"القسم {label} فارغ أو غير مفيد.")

    cta = section(content, "دعوة المتابعة:", "الهاشتاجات:")
    if not re.search(r"(?i)تابع|اشترك|follow", cta) or len(cta.split()) < 4:
        errors.append("دعوة المتابعة يجب أن تكون جملة مباشرة ومحددة.")

    tags = section(content, "الهاشتاجات:", "المصادر:")
    if len(re.findall(r"#[\\w\\u0600-\\u06FF]+", tags)) < 3:
        errors.append("أضف ثلاثة هاشتاجات مناسبة على الأقل.")
    if "#خدعة_نصرية" in tags:
        errors.append("يوجد خطأ إملائي في الهاشتاج: استخدم #خدعة_بصرية.")

    sources = section(content, "المصادر:")
    factual = bool(re.search(r"حقيقة غريبة|ظاهرة|دراسة|علمي|تاريخي|علمية|علميًا", kind_text + " " + content[:1500], re.I))
    if factual and not fiction and re.search(r"لا ينطبق|لا توجد مصادر|محتوى ترفيهي", sources, re.I):
        errors.append("المحتوى يقدم معلومة واقعية/علمية لكن قسم المصادر يقول لا ينطبق.")
    if re.search(r"المخ البشري بيتعب بسرعة|يخترع فراغ أبيض|تثبت أن ما نراه ليس بالضرورة واقعًا مطلقًا", content):
        errors.append("صياغة تفسيرية مبالغ فيها أو غير دقيقة؛ استخدم تفسيرًا متحفظًا ومحددًا.")
    return list(dict.fromkeys(errors))

def validate_report(content_path, content, report):
    if not isinstance(report, dict):
        return ["تقرير المراجعة ليس كائن JSON صالحًا."]
    errors = []
    if report.get("content_file") != content_path:
        errors.append("تقرير المراجعة لا يخص أحدث ملف محتوى.")
    if report.get("mode") != "creative_quality_review":
        errors.append("نوع تقرير المراجعة غير صحيح.")
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    if report.get("content_sha256") != digest:
        errors.append("تقرير المراجعة لا يطابق النسخة الحالية من المحتوى.")
    if report.get("status") != "passed" or report.get("checks_passed") is not True:
        errors.append("المراجعة الإبداعية لم تعتمد المحتوى.")
    if report.get("errors"):
        errors.append("تقرير المراجعة يحتوي أخطاء.")
    return errors

def main():
    content_files = [p for p in glob.glob("content/*.md") if not os.path.basename(p).startswith("verification_report_")]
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
    errors = validate_content(content) + validate_report(content_path, content, report)
    if errors:
        print("CONTENT APPROVAL: REJECTED")
        for error in errors:
            print("-", error)
        return 1
    print("CONTENT APPROVAL: PASSED")
    print("CONTENT:", content_path)
    print("QUALITY CHECKS: structure, script, scene completeness, timing, reveal, CTA, tags, review integrity")
    return 0

if __name__ == "__main__":
    sys.exit(main())

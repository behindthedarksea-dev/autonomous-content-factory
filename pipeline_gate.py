import glob
import json
import os
import sys


def is_scientific_content(content):
    return "حقيقة علمية" in content or "نوع المحتوى: حقيقة علمية" in content


def validate_report(content, report):
    errors = []
    if not is_scientific_content(content):
        return errors

    claims = report.get("claims")

    if not isinstance(claims, list):
        return ["ملف التحقق لا يحتوي على قائمة claims صالحة."]

    if is_scientific_content(content) and not claims:
        errors.append("المحتوى العلمي لا يحتوي على ادعاءات علمية تم استخراجها.")

    for index, item in enumerate(claims, 1):
        if item.get("search_error"):
            errors.append(f"الادعاء {index}: حدث خطأ أثناء البحث أو التقييم.")
            continue

        assessment = item.get("assessment")
        if not isinstance(assessment, dict):
            errors.append(f"الادعاء {index}: لا يوجد تقييم علمي مكتمل.")
            continue

        if assessment.get("status") != "SUPPORTED":
            errors.append(
                f"الادعاء {index}: الحالة {assessment.get('status', 'MISSING')} وليست SUPPORTED."
            )
            continue

        components = assessment.get("components")
        if not isinstance(components, list) or not components:
            errors.append(f"الادعاء {index}: لا توجد أجزاء علمية جرى تقييمها.")
            continue

        candidate_titles = {
            paper.get("title")
            for paper in item.get("research_candidates", [])
            if isinstance(paper, dict) and paper.get("title") and paper.get("doi") and paper.get("abstract", "").strip()
        }

        for part_index, component in enumerate(components, 1):
            if component.get("status") != "SUPPORTED":
                errors.append(
                    f"الادعاء {index}، الجزء {part_index}: غير مدعوم مباشرة."
                )
            if component.get("evidence_type") != "DIRECT_EVIDENCE":
                errors.append(
                    f"الادعاء {index}، الجزء {part_index}: الدليل ليس مباشرًا."
                )

            titles = component.get("evidence_titles")
            if not isinstance(titles, list) or not titles:
                errors.append(
                    f"الادعاء {index}، الجزء {part_index}: لا توجد مراجع محددة."
                )
            elif any(title not in candidate_titles for title in titles):
                errors.append(
                    f"الادعاء {index}، الجزء {part_index}: يوجد مرجع غير موجود ضمن نتائج البحث."
                )

    return errors


def main():
    content_files = [
        path for path in glob.glob("content/*.md")
        if not os.path.basename(path).startswith("verification_report_")
    ]
    report_files = glob.glob("content/verification_report_*.json")

    if not content_files:
        print("GATE FAILED: لم يتم العثور على ملف محتوى.")
        return 1
    if not report_files:
        print("GATE FAILED: لم يتم العثور على تقرير تحقق.")
        return 1

    content_path = max(content_files, key=os.path.getmtime)
    report_path = max(report_files, key=os.path.getmtime)

    with open(content_path, "r", encoding="utf-8") as handle:
        content = handle.read()
    with open(report_path, "r", encoding="utf-8") as handle:
        report = json.load(handle)

    if report.get("content_file") != content_path:
        print("GATE FAILED: تقرير التحقق لا يخص أحدث ملف محتوى.")
        print("CONTENT:", content_path)
        print("REPORT CONTENT:", report.get("content_file"))
        return 1

    errors = validate_report(content, report)
    if errors:
        print("CONTENT APPROVAL: REJECTED")
        for error in errors:
            print("-", error)
        return 1

    print("CONTENT APPROVAL: PASSED")
    print("CONTENT:", content_path)
    print("REPORT:", report_path)
    print("Scientific claims passed the strict evidence gate.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

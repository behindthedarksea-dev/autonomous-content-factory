import glob
import json
import os
import re
import sys


NON_ORIGINAL_TYPES = {
    "review", "book", "book-chapter", "editorial", "letter",
    "erratum", "proceedings-article", "reference-entry"
}


def is_scientific_content(content):
    return bool(re.search(
        r"(?im)^\s*نوع المحتوى\s*:\s*حقيقة علمية(?:\s|$|[،!؟])",
        str(content)
    ))


def validate_report(content, report):
    errors = []

    if not isinstance(report, dict):
        return ["ملف التحقق ليس كائن JSON صالحًا."]

    if not is_scientific_content(content):
        # Creative formats do not require scientific claim verification.
        return errors

    claims = report.get("claims")
    if not isinstance(claims, list):
        return ["ملف التحقق لا يحتوي على قائمة claims صالحة."]
    if not claims:
        return ["المحتوى العلمي لا يحتوي على ادعاءات علمية تم استخراجها."]

    for index, item in enumerate(claims, 1):
        if not isinstance(item, dict):
            errors.append(f"الادعاء {index}: سجل الادعاء غير صالح.")
            continue

        if item.get("search_error"):
            errors.append(f"الادعاء {index}: حدث خطأ أثناء البحث أو التقييم.")
            continue

        if not isinstance(item.get("claim"), str) or not item["claim"].strip():
            errors.append(f"الادعاء {index}: نص الادعاء مفقود.")
        
        assessment = item.get("assessment")
        if not isinstance(assessment, dict):
            errors.append(f"الادعاء {index}: لا يوجد تقييم علمي مكتمل.")
            continue

        if assessment.get("status") != "SUPPORTED":
            claim_text = item.get("claim", "نص الادعاء غير متاح")
            explanation = assessment.get("explanation", "لم يقدم التقرير تفسيرًا.")
            errors.append(
                f"الادعاء {index} ({claim_text}): الحالة "
                f"{assessment.get('status', 'MISSING')} وليست SUPPORTED. "
                f"سبب الرفض: {explanation}"
            )
            feedback_components = assessment.get("components", [])
            if not isinstance(feedback_components, list):
                feedback_components = []
            for part_index, component in enumerate(feedback_components, 1):
                if isinstance(component, dict) and component.get("status") != "SUPPORTED":
                    errors.append(
                        f"تفاصيل الجزء {part_index}: "
                        f"{component.get('claim_part', 'جزء غير محدد')}. "
                        f"{component.get('explanation', 'لا يوجد تفسير إضافي.')}"
                    )
            continue

        components = assessment.get("components")
        if not isinstance(components, list) or not components:
            errors.append(f"الادعاء {index}: لا توجد أجزاء علمية جرى تقييمها.")
            continue

        candidates = item.get("research_candidates", [])
        if not isinstance(candidates, list):
            errors.append(f"الادعاء {index}: قائمة المصادر المرشحة غير صالحة.")
            continue

        candidate_titles = set()
        for paper in candidates:
            if not isinstance(paper, dict):
                continue
            title = paper.get("title")
            doi = paper.get("doi")
            abstract = paper.get("abstract")
            publication_types = {
                str(paper.get("type") or "").casefold(),
                str(paper.get("type_crossref") or "").casefold()
            }
            if (
                isinstance(title, str) and title.strip()
                and isinstance(doi, str) and doi.strip()
                and isinstance(abstract, str) and abstract.strip()
                and not publication_types.intersection(NON_ORIGINAL_TYPES)
            ):
                candidate_titles.add(title)

        for part_index, component in enumerate(components, 1):
            if not isinstance(component, dict):
                errors.append(f"الادعاء {index}، الجزء {part_index}: سجل الجزء غير صالح.")
                continue

            if component.get("status") != "SUPPORTED":
                errors.append(f"الادعاء {index}، الجزء {part_index}: غير مدعوم مباشرة.")
            if component.get("evidence_type") != "DIRECT_EVIDENCE":
                errors.append(f"الادعاء {index}، الجزء {part_index}: الدليل ليس مباشرًا.")

            titles = component.get("evidence_titles")
            if not isinstance(titles, list) or not titles:
                errors.append(f"الادعاء {index}، الجزء {part_index}: لا توجد مراجع محددة.")
            elif any(not isinstance(title, str) or title not in candidate_titles for title in titles):
                errors.append(
                    f"الادعاء {index}، الجزء {part_index}: يوجد مرجع لا يطابق مصدرًا أصليًا صالحًا في نتائج البحث."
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

    try:
        with open(content_path, "r", encoding="utf-8") as handle:
            content = handle.read()
        with open(report_path, "r", encoding="utf-8") as handle:
            report = json.load(handle)
    except (OSError, json.JSONDecodeError) as error:
        print(f"GATE FAILED: تعذر قراءة المحتوى أو تقرير التحقق: {error}")
        return 1

    if not isinstance(report, dict):
        print("GATE FAILED: تقرير التحقق ليس كائن JSON صالحًا.")
        return 1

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
    if is_scientific_content(content):
        print("Scientific claims passed the strict evidence gate.")
    else:
        print("Non-scientific format: scientific evidence gate not applicable.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

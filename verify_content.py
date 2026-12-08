
import os
import re
import json
import glob
import time
import urllib.request
import urllib.parse

from datetime import datetime, timezone
from google import genai


API_KEY = os.environ.get("GEMINI_API_KEY")

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing")


def get_latest_content():

    files = glob.glob("content/*.md")

    if not files:
        raise RuntimeError("No content files found")

    latest = max(files, key=os.path.getmtime)

    with open(latest, "r", encoding="utf-8") as file:
        return latest, file.read()


def extract_claims(content):

    client = genai.Client(api_key=API_KEY)

    prompt = f"""
You are a scientific fact-checking assistant.

Read the following Arabic video content.

Extract only factual scientific claims
that can be checked against reliable sources.

Do not extract:
- Opinions
- Questions
- Calls to action
- Creative descriptions
- Fictional statements

Return ONLY valid JSON in this format:

{{
  "claims": [
    "Scientific claim 1",
    "Scientific claim 2"
  ]
}}

If there are no scientific claims, return:
{{"claims": []}}

CONTENT:
{content}
"""

    result = client.interactions.create(
        model="gemini-3.5-flash-lite",
        input=prompt
    )

    output = result.output_text.strip()

    output = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        output
    )

    data = json.loads(output)

    return data.get("claims", [])


def search_crossref(claim):

    params = urllib.parse.urlencode({
        "query.bibliographic": claim,
        "rows": 5,
        "select": "DOI,title,published,author,type"
    })

    url = "https://api.crossref.org/works?" + params

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "AutonomousContentFactory/1.0"
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(
            response.read().decode("utf-8")
        )

    results = []

    for paper in data["message"]["items"]:

        title = paper.get("title", ["No title"])[0]
        doi = paper.get("DOI")

        date_info = paper.get("published", {})
        date_parts = date_info.get("date-parts", [[None]])
        year = date_parts[0][0] if date_parts else None

        results.append({
            "title": title,
            "doi": doi,
            "year": year,
            "url": f"https://doi.org/{doi}" if doi else None
        })

    return results


def main():

    print("GENERAL CONTENT VERIFIER STARTED")

    source_file, content = get_latest_content()

    print(f"CONTENT FILE: {source_file}")

    claims = extract_claims(content)

    print(f"CLAIMS EXTRACTED: {len(claims)}")

    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "content_file": source_file,
        "claims": []
    }

    for index, claim in enumerate(claims, 1):

        print("\n" + "=" * 55)
        print(f"CLAIM {index}: {claim}")

        item = {
            "claim": claim,
            "status": "UNVERIFIED",
            "research_candidates": []
        }

        try:

            papers = search_crossref(claim)

            item["research_candidates"] = papers

            if papers:
                print(f"RESEARCH CANDIDATES FOUND: {len(papers)}")
            else:
                print("NO RESEARCH CANDIDATES FOUND")

            for paper in papers:
                print("TITLE:", paper["title"])
                print("DOI:", paper["doi"])

        except Exception as error:

            item["search_error"] = str(error)
            print("SEARCH ERROR:", error)

        report["claims"].append(item)

        time.sleep(1)

    os.makedirs("content", exist_ok=True)

    report_name = (
        "content/verification_report_"
        + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        + ".json"
    )

    with open(report_name, "w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("\n" + "=" * 55)
    print("VERIFICATION SEARCH COMPLETED")
    print("ALL CLAIMS REMAIN UNVERIFIED")
    print("REPORT:", report_name)
    print("=" * 55)


if __name__ == "__main__":
    main()

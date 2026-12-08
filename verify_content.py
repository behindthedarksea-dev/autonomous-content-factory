
import os
import re
import json
import glob
import time
import urllib.request
import urllib.parse
import urllib.error

from datetime import datetime, timezone
from google import genai


API_KEY = os.environ.get("GEMINI_API_KEY")

SEARCH_CACHE = {}

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing")


def get_latest_content():

    files = glob.glob("content/*.md")

    if not files:
        raise RuntimeError("No content files found")

    latest = max(files, key=os.path.getmtime)

    with open(latest, "r", encoding="utf-8") as file:
        return latest, file.read()


def normalize_query(query):

    return " ".join(query.casefold().split())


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


def generate_search_query(claim):

    client = genai.Client(api_key=API_KEY)

    prompt = f"""
Translate this Arabic scientific claim into a precise English
academic search query.

Requirements:
- Preserve the scientific meaning.
- Identify the main scientific concept.
- Use standard scientific terminology.
- Do not add facts that are not in the claim.
- Return ONLY the English search query.
- Maximum 20 words.

Arabic claim:
{claim}
"""

    result = client.interactions.create(
        model="gemini-3.5-flash-lite",
        input=prompt
    )

    return result.output_text.strip()


def search_openalex(query):

    cache_key = ("openalex", normalize_query(query))

    if cache_key in SEARCH_CACHE:
        print("OPENALEX: USING CACHED RESULTS")
        return SEARCH_CACHE[cache_key]

    params = urllib.parse.urlencode({
        "search": query,
        "per-page": 15,
        "sort": "relevance_score:desc"
    })

    url = "https://api.openalex.org/works?" + params

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "AutonomousContentFactory/1.0"
        }
    )

    data = None

    for attempt in range(3):

        try:

            with urllib.request.urlopen(request, timeout=45) as response:
                data = json.loads(response.read().decode("utf-8"))

            break

        except urllib.error.HTTPError as error:

            print(
                f"OpenAlex attempt {attempt + 1} failed: "
                f"HTTP {error.code}"
            )

            if error.code == 429:
                wait_time = 20 * (attempt + 1)
                print(f"Rate limited. Waiting {wait_time} seconds...")
                time.sleep(wait_time)

            elif error.code >= 500:
                time.sleep(10 * (attempt + 1))

            else:
                return []

        except Exception as error:

            print(f"OpenAlex attempt {attempt + 1} failed: {error}")
            time.sleep(10)

    if data is None:
        print("OPENALEX FAILED AFTER 3 ATTEMPTS")
        return []

    results = []

    for paper in data.get("results", []):

        title = paper.get("title") or "No title"

        doi = paper.get("doi")

        abstract = ""

        inverted_index = paper.get("abstract_inverted_index")

        if inverted_index:

            words = [""] * (
                max(max(positions) for positions in inverted_index.values()) + 1
            )

            for word, positions in inverted_index.items():

                for position in positions:
                    words[position] = word

            abstract = " ".join(words)

        results.append({
            "title": title,
            "doi": doi,
            "year": paper.get("publication_year"),
            "abstract": abstract,
            "url": paper.get("id"),
            "type": paper.get("type"),
            "type_crossref": paper.get("type_crossref")
        })

    SEARCH_CACHE[cache_key] = results

    return results


def search_europe_pmc(query):

    cache_key = ("europe_pmc", normalize_query(query))

    if cache_key in SEARCH_CACHE:
        print("EUROPE PMC: USING CACHED RESULTS")
        return SEARCH_CACHE[cache_key]

    params = urllib.parse.urlencode({
        "query": query,
        "format": "json",
        "pageSize": 5
    })

    url = (
        "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"
        + params
    )

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "AutonomousContentFactory/1.0"
        }
    )

    data = None

    for attempt in range(3):

        try:

            with urllib.request.urlopen(request, timeout=45) as response:
                data = json.loads(response.read().decode("utf-8"))

            break

        except urllib.error.HTTPError as error:

            print(
                f"Europe PMC attempt {attempt + 1} failed: "
                f"HTTP {error.code}"
            )

            if error.code == 429:
                time.sleep(15 * (attempt + 1))

            elif error.code >= 500:
                time.sleep(10 * (attempt + 1))

            else:
                return []

        except Exception as error:

            print(f"Europe PMC attempt {attempt + 1} failed: {error}")
            time.sleep(5 * (attempt + 1))

    if data is None:
        print("EUROPE PMC FAILED AFTER 3 ATTEMPTS")
        return []

    results = []

    for paper in data.get("resultList", {}).get("result", []):

        results.append({
            "title": paper.get("title", "No title"),
            "doi": paper.get("doi"),
            "year": paper.get("pubYear"),
            "abstract": paper.get("abstractText", ""),
            "url": (
                "https://europepmc.org/article/MED/"
                + str(paper.get("pmid", ""))
            ),
            "type": None,
            "type_crossref": None
        })

    SEARCH_CACHE[cache_key] = results

    return results


def search_crossref(query):

    cache_key = ("crossref", normalize_query(query))

    if cache_key in SEARCH_CACHE:
        print("CROSSREF: USING CACHED RESULTS")
        return SEARCH_CACHE[cache_key]

    params = urllib.parse.urlencode({
        "query.bibliographic": query,
        "rows": 15,
        "select": "title,DOI,published,abstract,type"
    })

    url = "https://api.crossref.org/works?" + params

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "AutonomousContentFactory/1.0"
        }
    )

    data = None

    for attempt in range(3):

        try:

            with urllib.request.urlopen(request, timeout=45) as response:
                data = json.loads(response.read().decode("utf-8"))

            break

        except urllib.error.HTTPError as error:

            print(
                f"Crossref attempt {attempt + 1} failed: "
                f"HTTP {error.code}"
            )

            if error.code == 429:
                time.sleep(15 * (attempt + 1))

            elif error.code >= 500:
                time.sleep(10 * (attempt + 1))

            else:
                return []

        except Exception as error:

            print(f"Crossref attempt {attempt + 1} failed: {error}")
            time.sleep(10)

    if data is None:
        print("CROSSREF FAILED AFTER 3 ATTEMPTS")
        return []

    results = []

    for paper in data.get("message", {}).get("items", []):

        titles = paper.get("title", [])

        title = titles[0] if titles else None

        doi = paper.get("DOI")

        if not title or not doi:
            continue

        published = paper.get("published", {}).get("date-parts", [])

        year = (
            published[0][0]
            if published and published[0]
            else None
        )

        results.append({
            "title": title,
            "doi": doi,
            "year": year,
            "abstract": paper.get("abstract", ""),
            "url": "https://doi.org/" + doi,
            "type": None,
            "type_crossref": paper.get("type")
        })

    SEARCH_CACHE[cache_key] = results

    return results


def evaluate_claim(claim, papers):

    usable_papers = [
        paper for paper in papers
        if paper.get("abstract", "").strip()
    ]

    if not usable_papers:

        return {
            "status": "INSUFFICIENT_EVIDENCE",
            "components": [],
            "explanation": "No research abstracts were available.",
            "limitations": "No abstracts available for evaluation."
        }

    evidence = []

    for paper in usable_papers:

        evidence.append({
            "title": paper["title"],
            "year": paper.get("year"),
            "doi": paper.get("doi"),
            "publication_type": paper.get("type"),
            "crossref_type": paper.get("type_crossref"),
            "abstract": paper["abstract"][:5000]
        })

    client = genai.Client(api_key=API_KEY)

    prompt = f"""
You are a strict scientific fact-checking assistant.

Evaluate the claim by splitting it into separate factual components.

For EACH component:

1. Identify the exact scientific statement.
2. Evaluate the evidence using abstracts, not paper titles alone.
3. Use publication metadata as an additional classification signal:

- If publication_type is "review", classify it as a review article.
- If publication_type is "article", do NOT assume it is an original experimental study.
  Inspect the abstract for clear evidence of original research or experiments.
- If publication_type is "dissertation", do NOT automatically classify it
  as experimental research. Inspect the abstract for methods and original results.
- If publication type is missing or unknown, rely on the abstract
  and do not assume the study type.

Publication metadata alone must NEVER prove a scientific claim.

4. Assign evidence_type using these strict rules:

DIRECT_EVIDENCE:
Use ONLY when an original research study directly investigates
the exact phenomenon described in the component.

INDIRECT_EVIDENCE:
Use when the research is scientifically relevant but does not
directly demonstrate the exact component.

REVIEW_ONLY:
Use when the available supporting sources are review articles
or literature reviews, without direct original experimental
evidence available in the supplied abstracts.

NO_CLEAR_EVIDENCE:
Use when no meaningful supporting evidence is available.

5. A review article must NEVER be classified as DIRECT_EVIDENCE.
6. Do not assume that evidence for one component proves another.
7. Do not use paper titles alone as evidence.
8. If evidence is indirect, review-only, or incomplete,
   the component status must be INSUFFICIENT_EVIDENCE.
9. Do not claim that a study is experimental unless its abstract
   clearly indicates an experiment or original investigation.
10. Use ONLY the supplied abstracts and metadata.
11. Never invent authors, papers, citations, findings, or references.
12. Every evidence title must exactly match a supplied paper title.

The overall claim can be SUPPORTED only if ALL components
have DIRECT_EVIDENCE and are directly supported by the abstracts.

The overall claim can be CONTRADICTED only if at least one
component is directly contradicted by strong evidence.

Otherwise, use INSUFFICIENT_EVIDENCE.

Return ONLY valid JSON:

{{
  "status": "INSUFFICIENT_EVIDENCE",
  "components": [
    {{
      "claim_part": "Specific factual component",
      "status": "INSUFFICIENT_EVIDENCE",
      "explanation": "Arabic explanation",
      "evidence_titles": [],
      "evidence_type": "NO_CLEAR_EVIDENCE"
    }}
  ],
  "explanation": "Overall explanation in Arabic",
  "limitations": "Limitations in Arabic"
}}

Allowed statuses:
SUPPORTED
CONTRADICTED
INSUFFICIENT_EVIDENCE

Allowed evidence types:
DIRECT_EVIDENCE
INDIRECT_EVIDENCE
REVIEW_ONLY
NO_CLEAR_EVIDENCE

CLAIM:
{claim}

ABSTRACTS:
{json.dumps(evidence, ensure_ascii=False)}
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

    assessment = json.loads(output)

    allowed_statuses = [
        "SUPPORTED",
        "CONTRADICTED",
        "INSUFFICIENT_EVIDENCE"
    ]

    allowed_evidence_types = [
        "DIRECT_EVIDENCE",
        "INDIRECT_EVIDENCE",
        "REVIEW_ONLY",
        "NO_CLEAR_EVIDENCE"
    ]

    non_original_types = [
        "review",
        "book",
        "book-chapter",
        "editorial",
        "letter",
        "erratum"
    ]

    if assessment.get("status") not in allowed_statuses:
        raise ValueError("Invalid scientific assessment status")

    components = assessment.get("components", [])

    if not isinstance(components, list) or not components:
        raise ValueError("No claim components returned")

    for component in components:

        if component.get("status") not in allowed_statuses:
            raise ValueError("Invalid component assessment status")

        if component.get("evidence_type") not in allowed_evidence_types:
            raise ValueError("Invalid evidence type")

        evidence_type = component.get("evidence_type")

        if evidence_type == "DIRECT_EVIDENCE":

            evidence_titles = component.get("evidence_titles", [])

            supporting_sources = [
                paper for paper in usable_papers
                if paper.get("title") in evidence_titles
            ]

            if not supporting_sources:

                component["status"] = "INSUFFICIENT_EVIDENCE"
                component["evidence_type"] = "NO_CLEAR_EVIDENCE"

            else:

                source_types = []

                for paper in supporting_sources:

                    source_types.extend([
                        str(paper.get("type") or "").casefold(),
                        str(paper.get("type_crossref") or "").casefold()
                    ])

                    print("VALIDATING SOURCE:", paper["title"])
                    print("SOURCE TYPE:", paper.get("type"))
                    print("CROSSREF TYPE:", paper.get("type_crossref"))
                    print(
                        "SOURCE ABSTRACT:",
                        paper.get("abstract", "")[:1500]
                    )

                if any(
                    source_type in non_original_types
                    for source_type in source_types
                ):

                    component["status"] = "INSUFFICIENT_EVIDENCE"
                    component["evidence_type"] = "REVIEW_ONLY"

        else:

            component["status"] = "INSUFFICIENT_EVIDENCE"

    if any(
        component["status"] == "CONTRADICTED"
        and component["evidence_type"] == "DIRECT_EVIDENCE"
        for component in components
    ):

        assessment["status"] = "CONTRADICTED"

    elif all(
        component["status"] == "SUPPORTED"
        and component["evidence_type"] == "DIRECT_EVIDENCE"
        for component in components
    ):

        assessment["status"] = "SUPPORTED"

    else:

        assessment["status"] = "INSUFFICIENT_EVIDENCE"

    return assessment


def filter_relevant_papers(claim, papers):

    if not papers:
        return []

    client = genai.Client(api_key=API_KEY)

    prompt = f"""
You are a strict scientific research relevance filter.

Compare the scientific claim with each research paper.

Keep a paper if:
1. It studies the same specific object when one is named.
2. It directly studies the claimed phenomenon OR provides
   scientifically relevant evidence about one component of the claim.
3. Its abstract contains information that can help evaluate
   the claim, even if the evidence is indirect.

Reject papers that:
1. Study a different object without a clear scientific connection.
2. Mention only general topics without relevant evidence.
3. Have no meaningful connection to the claim.

Do not treat indirect relevance as proof of the claim.

Return ONLY valid JSON:

{{
  "relevant_indices": []
}}

Use only the paper numbers provided.
If no paper is relevant, return an empty list.

CLAIM:
{claim}

PAPERS:
{json.dumps([
    {
        "number": i,
        "title": p["title"],
        "abstract": p.get("abstract", "")[:3000]
    }
    for i, p in enumerate(papers)
], ensure_ascii=False)}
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

    indices = data.get("relevant_indices", [])

    print("FILTER RETURNED INDICES:", indices)
    print("INDEX TYPES:", [type(i).__name__ for i in indices])

    valid_indices = []
    seen_indices = set()

    for i in indices:

        if (
            isinstance(i, int)
            and not isinstance(i, bool)
            and 0 <= i < len(papers)
            and i not in seen_indices
        ):

            valid_indices.append(i)
            seen_indices.add(i)

    return [papers[i] for i in valid_indices]


def is_scientific_content(content):
    return bool(re.search(
        r"(?im)^\\s*نوع المحتوى\\s*:\\s*حقيقة علمية(?:\\s|$|[،!؟])",
        str(content)
    ))


def main():

    print("GENERAL CONTENT VERIFIER STARTED")

    source_file, content = get_latest_content()

    print(f"CONTENT FILE: {source_file}")

    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "content_file": source_file,
        "claims": []
    }

    if not is_scientific_content(content):
        report["verification_skipped_reason"] = (
            "Non-scientific content type; scientific claim verification is not applicable."
        )
        os.makedirs("content", exist_ok=True)
        report_name = (
            "content/verification_report_"
            + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            + ".json"
        )
        with open(report_name, "w", encoding="utf-8") as file:
            json.dump(report, file, ensure_ascii=False, indent=2)
        print("NON-SCIENTIFIC CONTENT: SKIPPING SCIENTIFIC RESEARCH")
        print("CLAIMS EXTRACTED: 0")
        print("REPORT:", report_name)
        return

    claims = extract_claims(content)

    print(f"CLAIMS EXTRACTED: {len(claims)}")

    for index, claim in enumerate(claims, 1):

        print("\n" + "=" * 55)
        print(f"CLAIM {index}: {claim}")

        item = {
            "claim": claim,
            "status": "UNVERIFIED",
            "research_candidates": []
        }

        try:

            search_query = generate_search_query(claim)

            print("ENGLISH SEARCH QUERY:", search_query)

            papers = search_openalex(search_query)

            if not papers:

                print("OPENALEX: NO RESULTS. TRYING EUROPE PMC...")

                papers = search_europe_pmc(search_query)

            if not papers:

                print(
                    "OPENALEX AND EUROPE PMC: "
                    "NO RESULTS. TRYING CROSSREF..."
                )

                papers = search_crossref(search_query)

            print("TOTAL RESEARCH CANDIDATES:", len(papers))

            papers = filter_relevant_papers(claim, papers)

            item["research_candidates"] = papers

            if papers:

                print(f"RESEARCH CANDIDATES FOUND: {len(papers)}")

            else:

                print("NO RESEARCH CANDIDATES FOUND")

            for paper in papers:

                print("TITLE:", paper["title"])
                print("PUBLICATION TYPE:", paper.get("type"))
                print("CROSSREF TYPE:", paper.get("type_crossref"))
                print("DOI:", paper.get("doi"))

            assessment = evaluate_claim(claim, papers)

            item["assessment"] = assessment

            print("\nSCIENTIFIC ASSESSMENT:")
            print("STATUS:", assessment["status"])

            for component in assessment.get("components", []):

                print("CLAIM PART:", component.get("claim_part"))
                print("PART STATUS:", component.get("status"))
                print("EVIDENCE TYPE:", component.get("evidence_type"))
                print("PART EXPLANATION:", component.get("explanation"))
                print("EVIDENCE:", component.get("evidence_titles"))
                print("-" * 40)

            print("EXPLANATION:", assessment["explanation"])
            print("LIMITATIONS:", assessment["limitations"])

        except Exception as error:

            item["search_error"] = str(error)

            print("SEARCH ERROR:", error)

        report["claims"].append(item)

        time.sleep(5)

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
    supported_count = sum(
        1 for claim_item in report["claims"]
        if claim_item.get("assessment", {}).get("status") == "SUPPORTED"
    )
    insufficient_count = sum(
        1 for claim_item in report["claims"]
        if claim_item.get("assessment", {}).get("status") == "INSUFFICIENT_EVIDENCE"
    )
    contradicted_count = sum(
        1 for claim_item in report["claims"]
        if claim_item.get("assessment", {}).get("status") == "CONTRADICTED"
    )
    error_count = sum(1 for claim_item in report["claims"] if claim_item.get("search_error"))
    print(f"CLAIM SUMMARY: {supported_count} supported, {insufficient_count} insufficient, {contradicted_count} contradicted, {error_count} errors")
    print("REPORT:", report_name)
    print("=" * 55)

    print("SEARCH CACHE ENTRIES:", len(SEARCH_CACHE))


if __name__ == "__main__":
    main()

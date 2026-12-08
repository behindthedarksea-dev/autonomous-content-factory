
import json
import urllib.request
import urllib.parse
import time

# ادعاءات تجريبية لاختبار البحث العلمي
claims = [
    "The average orbital speed of the Moon around Earth is approximately 1.022 kilometers per second",
    "Earth gravity keeps the Moon in orbit around Earth",
    "The Moon is in continuous free fall around Earth"
]

def search_research(claim):

    params = urllib.parse.urlencode({
        "query.bibliographic": claim,
        "rows": 5,
        "select": "DOI,title,published-print,published-online,type"
    })

    url = "https://api.crossref.org/works?" + params

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "AutonomousContentFactory/1.0"
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))

    return data["message"]["items"]


def main():

    print("SCIENTIFIC RESEARCH SEARCH STARTED")

    for index, claim in enumerate(claims, 1):

        print("\n" + "=" * 55)
        print(f"CLAIM {index}: {claim}")
        print("=" * 55)

        try:
            papers = search_research(claim)

            if not papers:
                print("NO RESEARCH RESULTS FOUND")
                continue

            for number, paper in enumerate(papers, 1):

                title = paper.get("title", ["No title"])[0]
                doi = paper.get("DOI", "No DOI")

                date_info = (
                    paper.get("published-print")
                    or paper.get("published-online")
                    or {}
                )

                date_parts = date_info.get("date-parts", [[None]])
                year = date_parts[0][0] if date_parts else "Unknown"

                print(f"\nResearch {number}: {title}")
                print(f"Year: {year}")
                print(f"DOI: {doi}")

        except Exception as error:
            print(f"SEARCH ERROR: {error}")

        time.sleep(1)

    print("\n" + "=" * 55)
    print("SEARCH COMPLETED")
    print("IMPORTANT: Research discovery is NOT scientific verification.")
    print("All claims remain UNVERIFIED until evidence is reviewed.")
    print("=" * 55)


if __name__ == "__main__":
    main()

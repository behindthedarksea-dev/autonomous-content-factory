
import json
import urllib.request
import urllib.parse

params = urllib.parse.urlencode({
    "query.bibliographic": "moon orbital mechanics",
    "rows": 3,
    "select": "DOI,title,published"
})

url = "https://api.crossref.org/works?" + params

request = urllib.request.Request(
    url,
    headers={
        "User-Agent": "AutonomousContentFactory/1.0"
    }
)

try:
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))

    papers = data["message"]["items"]

    if not papers:
        raise RuntimeError("No research results found")

    print("SUCCESS: Crossref connection works!")

    for index, paper in enumerate(papers, 1):
        title = paper.get("title", ["No title"])[0]
        doi = paper.get("DOI", "No DOI")

        print(f"\nPaper {index}: {title}")
        print(f"DOI: {doi}")

except Exception as error:
    print("CROSSREF TEST FAILED:")
    print(error)
    raise

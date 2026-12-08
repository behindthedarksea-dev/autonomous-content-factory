
import json
import re
import urllib.request
from html.parser import HTMLParser


# Remove HTML tags and extract readable page text
class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self):
        return " ".join(self.parts)


# Trusted NASA sources for our first test
claims = [
    {
        "claim": "The Moon's average orbital speed is 1.022 km/s",
        "url": "https://nssdc.gsfc.nasa.gov/planetary/factsheet/moonfact.html",
        "required": [
            "mean orbital velocity",
            "1.022"
        ]
    },
    {
        "claim": "Earth gravity keeps the Moon in orbit",
        "url": "https://www.nasa.gov/learning-resources/for-kids-and-students/what-is-microgravity-2/",
        "required": [
            "moon stays in orbit around earth",
            "gravity"
        ]
    },
    {
        "claim": "The Moon is continuously falling around Earth",
        "url": "https://www.nasa.gov/learning-resources/for-kids-and-students/what-is-microgravity-2/",
        "required": [
            "moon also is falling around earth"
        ]
    }
]


def fetch_page(url):

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "AutonomousContentFactory/1.0"
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        html = response.read().decode("utf-8", errors="replace")

    parser = TextExtractor()
    parser.feed(html)

    text = " ".join(parser.parts)
    text = re.sub(r"\s+", " ", text)

    return text.casefold()


def main():

    print("NASA EVIDENCE CHECK STARTED")

    cache = {}

    for index, item in enumerate(claims, 1):

        print("\n" + "=" * 55)
        print(f"CLAIM {index}: {item['claim']}")
        print("=" * 55)

        try:

            url = item["url"]

            if url not in cache:
                cache[url] = fetch_page(url)

            page_text = cache[url]

            missing = [
                phrase for phrase in item["required"]
                if phrase.casefold() not in page_text
            ]

            if not missing:

                print("STATUS: EVIDENCE_FOUND")
                print("SOURCE: " + url)
                print("MATCHED EVIDENCE:")

                for phrase in item["required"]:
                    print("- " + phrase)

            else:

                print("STATUS: UNVERIFIED")
                print("SOURCE: " + url)
                print("Missing evidence:")
                for phrase in missing:
                    print("- " + phrase)

        except Exception as error:

            print("STATUS: SOURCE_UNAVAILABLE")
            print("ERROR: " + str(error))

    print("\n" + "=" * 55)
    print("NASA EVIDENCE CHECK COMPLETED")
    print("A source match is not automatic scientific approval.")
    print("=" * 55)


if __name__ == "__main__":
    main()

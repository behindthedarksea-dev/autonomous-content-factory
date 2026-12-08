
import os
import json
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone

API_KEY = os.environ.get("GEMINI_API_KEY")

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing")

categories = [
    "لغز بصري يشجع المشاهد على اكتشاف شيء مخفي",
    "موقف صعب يختار فيه المشاهد بين قرارين",
    "حقيقة علمية مدهشة ودقيقة",
    "تحقيق تفاعلي خيالي مع توضيح أنه خيالي"
]

today = datetime.now(timezone.utc)
category = categories[today.timetuple().tm_yday % len(categories)]

prompt = f"""
أنت كاتب محتوى محترف لقناة عربية تفاعلية.

نوع محتوى اليوم: {category}

اكتب فيديو قصير مدته 40 إلى 60 ثانية.

الشروط:
- خطاف قوي في أول ثانيتين.
- لغة عربية سهلة ومشوقة.
- شجع المشاهد على التعليق والمشاركة.
- لا تخترع حقائق علمية.
- لا تنسب القصص الخيالية إلى أحداث حقيقية.
- تجنب الأفكار المكررة.

رتب النتيجة هكذا:

العنوان:
نوع المحتوى:
النص الصوتي:
وصف المشاهد:
سؤال التفاعل:
وصف المنشور:
الهاشتاجات:
"""

url = (
    "https://generativelanguage.googleapis.com/"
    "v1beta/models/gemini-3.5-flash-lite:generateContent"
)

payload = {
    "contents": [
        {
            "parts": [{"text": prompt}]
        }
    ],
    "generationConfig": {
        "temperature": 0.8,
        "maxOutputTokens": 2048
    }
}

request_data = json.dumps(payload).encode("utf-8")

for attempt in range(5):
    request = urllib.request.Request(
        url,
        data=request_data,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": API_KEY
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            result = json.loads(response.read().decode("utf-8"))

        output = "\n".join(
            part.get("text", "")
            for candidate in result.get("candidates", [])
            for part in candidate.get("content", {}).get("parts", [])
        ).strip()

        if not output:
            raise RuntimeError("Gemini returned no text")

        break

        except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        print(f"ssssssssssssssssssssssssssssssssssssssssssssssssssssss: {error.code}")
        print(f"HTTP ERROR: {error.code}")
        print(f"GOOGLE DETAILS: {details}")

        if error.code not in (429, 500, 502, 503, 504):
            raise

        if attempt == 4:
            raise

        wait = 5 * (2 ** attempt)
        print(f"Retrying in {wait} seconds...")
        time.sleep(wait)
        if error.code not in (429, 500, 502, 503, 504):
            raise

        if attempt == 4:
            raise

        wait = 5 * (2 ** attempt)
        print(f"HTTP {error.code}. Retrying in {wait} seconds...")
        time.sleep(wait)

os.makedirs("content", exist_ok=True)

filename = today.strftime("content/%Y-%m-%d.md")

with open(filename, "w", encoding="utf-8") as file:
    file.write("# محتوى اليوم\n\n")
    file.write(output)
    file.write("\n")

print(f"SUCCESS: {filename}")

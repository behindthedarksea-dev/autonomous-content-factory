
import os
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone

API_KEY = os.environ.get("GEMINI_API_KEY")

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing")

categories = [
    "لغز بصري يشجع المشاهد على اكتشاف شيء مخفي",
    "موقف صعب يختار فيه المشاهد بين قرارين",
    "حقيقة علمية مدهشة، دقيقة ويمكن التحقق منها",
    "تحقيق تفاعلي خيالي، مع توضيح أنه خيالي"
]

today = datetime.now(timezone.utc)
category = categories[today.timetuple().tm_yday % len(categories)]

prompt = f"""
أنت كاتب محتوى محترف لقناة عربية ترفيهية تفاعلية.

نوع محتوى اليوم: {category}

اكتب محتوى فيديو قصير مدته من 40 إلى 60 ثانية.

الجمهور: الشباب ومحبو الألغاز والغموض والحقائق.
اللغة: عربية سهلة ومشوقة ومناسبة للتعليق الصوتي.

الشروط:
- ابدأ بخطاف قوي في أول ثانيتين.
- اجعل المشاهد يريد إكمال الفيديو.
- شجع المشاهد على التعليق والمشاركة.
- لا تستخدم معلومات علمية غير مؤكدة.
- لا تنسب قصصًا خيالية إلى أحداث حقيقية.
- لا تكرر أفكارًا عامة أو مستهلكة.

أخرج النتيجة بهذا الترتيب:

العنوان:
نوع المحتوى:
النص الصوتي:
وصف المشاهد:
سؤال التفاعل:
وصف المنشور:
الهاشتاجات:

اكتب بالعربية فقط.
"""

url = "https://generativelanguage.googleapis.com/v1beta/interactions"

payload = {
    "model": "gemini-4-hydrogen",
    "input": prompt
}

request = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Content-Type": "application/json",
        "x-goog-api-key": API_KEY
    },
    method="POST"
)

try:
    with urllib.request.urlopen(request, timeout=180) as response:
        result = json.loads(response.read().decode("utf-8"))

    output = result.get("output_text", "")

    if not output:
        raise RuntimeError("Gemini returned no text output")

    os.makedirs("content", exist_ok=True)

    filename = today.strftime("content/%Y-%m-%d.md")

    with open(filename, "w", encoding="utf-8") as file:
        file.write("# محتوى اليوم\n\n")
        file.write(output)
        file.write("\n")

    print(f"Content created successfully: {filename}")

except urllib.error.HTTPError as error:
    print(f"Gemini API error: HTTP {error.code}")
    raise
except Exception as error:
    print(f"Generation failed: {error}")
    raise

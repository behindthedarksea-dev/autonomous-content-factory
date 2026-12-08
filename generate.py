
import os
import time
from datetime import datetime, timezone
from google import genai

API_KEY = os.environ.get("GEMINI_API_KEY")

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing")

categories = [
    "لغز بصري",
    "موقف صعب واختيار بين قرارين",
    "حقيقة علمية مدهشة",
    "تحقيق تفاعلي خيالي"
]

today = datetime.now(timezone.utc)
category = categories[today.timetuple().tm_yday % len(categories)]

prompt = f"""
أنت كاتب محتوى محترف لقناة عربية تفاعلية.

نوع المحتوى: {category}

اكتب فيديو مدته 40 إلى 60 ثانية.

الشروط:
- خطاف قوي في أول ثانيتين.
- لغة عربية سهلة ومشوقة.
- شجع المشاهد على التعليق والمشاركة.
- لا تخترع حقائق علمية.
- وضح أن التحقيق خيالي إذا كان خياليًا.
- تجنب الأفكار المكررة.

اكتب:
العنوان:
نوع المحتوى:
النص الصوتي:
وصف المشاهد:
سؤال التفاعل:
وصف المنشور:
الهاشتاجات:
"""

client = genai.Client(
    enterprise=True,
    api_key=API_KEY
)

output = ""

for attempt in range(5):
    try:
        result = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=prompt
        )

        output = result.output_text.strip()

        if not output:
            raise RuntimeError("Gemini returned empty content")

        break

    except Exception as error:
        print(f"Attempt {attempt + 1} failed: {error}")

        if attempt == 4:
            raise

        time.sleep(5 * (2 ** attempt))

os.makedirs("content", exist_ok=True)

filename = today.strftime("content/%Y-%m-%d.md")

with open(filename, "w", encoding="utf-8") as file:
    file.write("# محتوى اليوم\n\n")
    file.write(output)
    file.write("\n")

print(f"SUCCESS: {filename}")

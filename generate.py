import os
import re
import time
from datetime import datetime, timezone
from google import genai

API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing")

client = genai.Client(api_key=API_KEY)
categories = [
    "لغز تفاعلي بصري",
    "موقف أخلاقي صعب واختياران",
    "قصة رعب أو غموض خيالية ومعلنة بوضوح",
    "قصة تاريخية مشوقة مع تجنب التفاصيل غير المؤكدة",
    "علم النفس وفهم السلوك بطريقة مبسطة",
    "حقيقة غريبة قابلة للتحقق"
]
today = datetime.now(timezone.utc)
category = categories[today.timetuple().tm_yday % len(categories)]

prompt = f"""
أنت مدير إبداعي لقناة عربية هدفها زيادة التعليقات والمشاركات والمتابعين.
أنشئ حزمة فيديو كاملة مدتها بالضبط 150 ثانية (دقيقتان ونصف).
نوع اليوم: {category}

قواعد:
- اكتب بالعربية المصرية السهلة والطبيعية، دون مقدم يظهر أمام الكاميرا.
- خطاف صادم/فضولي في أول 3 ثوانٍ، وتصاعد مستمر، وسؤال تفاعلي في المنتصف، ونهاية تشجع التعليقات.
- النص الصوتي مناسب فعلًا لـ150 ثانية: تقريبًا 260 إلى 320 كلمة عربية. لا تختصره إلى دقيقة.
- لا تقدم الخيال على أنه حقيقة. اكتب بوضوح "قصة خيالية" عند استخدامه.
- في الحقائق التاريخية/العلمية/النفسية لا تخترع أرقامًا أو مصادر أو نتائج؛ إذا لم تكن متأكدًا حوّل الفكرة إلى سؤال أو رأي أو سيناريو افتراضي.
- ابتعد عن الأفكار العامة المكررة، واجعل السؤال النهائي محددًا ويقسم الآراء.
- قسم الفيديو إلى 10 مشاهد، كل مشهد 15 ثانية، مع وصف صورة قابل للتوليد، وحركة كاميرا/عنصر واضحة، ونص شاشة قصير، ومؤثر صوتي.
- حافظ على تناسق الشخصية والألوان بين المشاهد.
- اقترح موسيقى خلفية ومؤثرات، ووصف منشور و5-8 هاشتاجات.

أخرج بالتنسيق التالي حرفيًا:
العنوان:
نوع المحتوى:
هل القصة خيالية؟:
فكرة الفيديو:
النص الصوتي:
(النص كاملًا)
المشاهد:
المشهد 1 (00:00-00:15):
الوصف البصري:
الحركة:
نص الشاشة:
المؤثر الصوتي:
... أكمل حتى المشهد 10 (02:15-02:30)
الموسيقى:
سؤال التفاعل:
وصف المنشور:
الهاشتاجات:
ملاحظات الإنتاج:
"""

output = ""
for attempt in range(5):
    try:
        result = client.interactions.create(model="gemini-3.5-flash-lite", input=prompt)
        output = (result.output_text or "").strip()
        if len(output) < 1200:
            raise RuntimeError(f"Generated package too short ({len(output)} chars)")
        break
    except Exception as error:
        print(f"Generation attempt {attempt + 1} failed: {error}")
        if attempt == 4:
            raise
        time.sleep(4 * (2 ** attempt))

os.makedirs("content", exist_ok=True)
filename = today.strftime("content/%Y-%m-%d.md")
with open(filename, "w", encoding="utf-8") as f:
    f.write("# حزمة محتوى Behind The Dark Sea\n\n")
    f.write(f"**تاريخ الإنشاء:** {today.isoformat()}\n")
    f.write(f"**المدة المستهدفة:** 150 ثانية\n")
    f.write(f"**الفئة:** {category}\n\n")
    f.write(output + "\n")
print(f"SUCCESS: {filename}")

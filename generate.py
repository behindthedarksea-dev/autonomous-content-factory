import glob
import os
import re
import time
from datetime import datetime, timezone
from google import genai

API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing")

MODEL = "gemini-3.5-flash-lite"
FORMATS = [
    "لغز ذكاء له حل عادل",
    "اكتشف الخطأ أو التفصيلة المخفية",
    "اختبار ملاحظة أو سرعة بديهة",
    "تحقيق تفاعلي خيالي",
    "قصة غموض قصيرة بنهاية مفاجئة",
    "اختيار صعب يفتح نقاشًا",
    "حقيقة غريبة بصياغة حذرة",
    "خدعة نفسية أو إدراكية آمنة"
]

today = datetime.now(timezone.utc)
format_index = (today.timetuple().tm_yday - 1) % len(FORMATS)
content_format = FORMATS[format_index]

recent_topics = []
for path in sorted(glob.glob("content/*.md"), key=os.path.getmtime, reverse=True):
    name = os.path.basename(path)
    if name.startswith("verification_report_") or name == today.strftime("%Y-%m-%d.md"):
        continue
    try:
        with open(path, encoding="utf-8") as handle:
            old = handle.read(2500)
    except OSError:
        continue
    title = re.search(r"(?m)^العنوان\s*:\s*(.+)$", old)
    kind = re.search(r"(?m)^نوع المحتوى\s*:\s*(.+)$", old)
    if title:
        recent_topics.append(f"- {title.group(1).strip()} | {kind.group(1).strip() if kind else 'غير محدد'}")
    if len(recent_topics) >= 20:
        break

feedback = os.environ.get("VERIFICATION_FEEDBACK", "").strip()
prompt = f"""
أنت مدير نمو ومخرج وكاتب فيديوهات قصيرة محترف لقناة عربية اسمها Behind The Dark Sea.
مهمتك ليست كتابة مقال؛ مهمتك صنع فيديو قصير يزيد الاحتفاظ بالمشاهدة والتعليقات والمشاركات واحتمال متابعة القناة.

صيغة اليوم: {content_format}
ملاحظات تحسين من المحاولة السابقة:
{feedback or "لا توجد."}

موضوعات آخر الفيديوهات لتجنب التكرار:
{chr(10).join(recent_topics) if recent_topics else "لا توجد موضوعات سابقة."}

قواعد النمو:
- فيديو عمودي 9:16 مدته 40 إلى 60 ثانية.
- أول جملة خلال أول ثانيتين: فضول/تحدي/صدمة، من غير مقدمة أو ترحيب.
- افتح فجوة فضول، ثم صعّدها كل عدة ثوانٍ، ولا تكشف الحل مبكرًا.
- استخدم جملًا عربية قصيرة سهلة للأداء الصوتي، باللهجة المصرية البيضاء أو عربية بسيطة طبيعية.
- اجعل الفكرة مفهومة من أول مشاهدة، وبها تفصيلة واحدة قوية يتذكرها المشاهد.
- لا تطلب لايك ومتابعة وتعليق كلها في نفس النفس؛ CTA واحد واضح ومحدد.
- شجّع إجابة حقيقية: "اكتب اختيارك قبل ما تشوف الحل"، "مين لاحظ..."، "اكتب رقم..."
- لا تستخدم "لن تصدق" أو "الأغرب في العالم" إلا لو المحتوى يبررها.
- لا تكرر فكرة أو حبكة أو سؤالًا من القائمة السابقة حتى لو تغير العنوان.
- لا تقدم خيالًا على أنه حادثة حقيقية. أي قصة أو تحقيق مختلق يجب أن يقال بوضوح إنه خيالي.
- الحقائق الغريبة فقط: استخدم ما تعرف أنه صحيح بدرجة معقولة، وقل "تشير بعض الدراسات" أو "قد يحدث" عند عدم اليقين. لا تخترع أرقامًا أو أسماء دراسات أو مصادر. لو المعلومة غير مضمونة استبدلها بفكرة ترفيهية.
- الألغاز يجب أن يكون لها حل واحد منطقي، وكل القرائن اللازمة موجودة في الفيديو. لا تجعل الحل يعتمد على معلومة مخفية أو تلاعب لغوي غير معلن.
- الاختيارات الصعبة لا تملك إجابة صحيحة واحدة، واعرض نتيجتين واقعيتين بوضوح.
- لا تستخدم محتوى مؤذيًا أو تحريضًا أو إذلالًا أو معلومات شخصية.

اكتب حزمة إنتاج كاملة بهذا التنسيق الحرفي، ولا تحذف أي قسم:

العنوان:
نوع المحتوى:
هدف التفاعل:
فكرة الفيديو:
الخطاف (أول ثانيتين):
النص الصوتي:
المشاهد:
المشهد 1:
التوقيت:
الوصف البصري:
Leonardo image prompt:
النص على الشاشة:
الصوت والمؤثرات:
(أضف 5 إلى 7 مشاهد مرقمة بنفس الحقول، مع وصف بصري واضح ومتناسق)

لحظة التفاعل:
الحل أو الكشف النهائي:
(لو لغز/اختبار/تحقيق: اكتب الحل والمنطق بوضوح هنا، ولا تكشفه قبل وقته في النص الصوتي. لو اختيار: اكتب أنه لا توجد إجابة صحيحة واحدة. لو قصة: اكتب قفلة القصة.)

الموسيقى:
وصف المنشور:
تعليق مثبت مقترح:
دعوة المتابعة:
الهاشتاجات:
المصادر:
(اكتب "لا ينطبق - محتوى ترفيهي/خيالي" إذا لم توجد حقائق تحتاج مصدرًا. لا تخترع مصادر.)

اجعل الـ image prompts باللغة الإنجليزية ومناسبة لتوليد صور متتابعة، بدون كتابة نص داخل الصورة، ولا وجه مقدم أمام الكاميرا.
"""

client = genai.Client(api_key=API_KEY)
output = ""
for attempt in range(5):
    try:
        result = client.interactions.create(model=MODEL, input=prompt)
        output = (result.output_text or "").strip()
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
with open(filename, "w", encoding="utf-8") as handle:
    handle.write("# حزمة محتوى اليوم\n\n")
    handle.write(output + "\n")
print(f"SUCCESS: {filename}")
print(f"FORMAT: {content_format}")

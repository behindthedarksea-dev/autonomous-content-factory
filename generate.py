
import glob
import os
import re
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

recent_topics = []
today_filename = today.strftime("%Y-%m-%d.md")
recent_files = sorted(
    glob.glob("content/*.md"),
    key=os.path.getmtime,
    reverse=True
)

for path in recent_files:
    if os.path.basename(path) == today_filename:
        continue
    if os.path.basename(path).startswith("verification_report_"):
        continue

    try:
        with open(path, "r", encoding="utf-8") as file:
            previous_content = file.read(3000)
    except OSError:
        continue

    title_match = re.search(
        r"(?m)^العنوان\\s*:\\s*(.+)$",
        previous_content
    )
    type_match = re.search(
        r"(?m)^نوع المحتوى\\s*:\\s*(.+)$",
        previous_content
    )

    if title_match:
        previous_title = title_match.group(1).strip()
        previous_type = type_match.group(1).strip() if type_match else "غير محدد"
        recent_topics.append(f"- {previous_title} (النوع: {previous_type})")

    if len(recent_topics) >= 12:
        break

recent_topics_text = (
    "\\n".join(recent_topics)
    if recent_topics
    else "لا توجد موضوعات سابقة محفوظة."
)


verification_feedback = os.environ.get("VERIFICATION_FEEDBACK", "").strip()

prompt = f"""
أنت مدير تحرير وكاتب محتوى محترف لقناة عربية كبيرة.

نوع المحتوى المطلوب: {category}

ملاحظات التحقق من المحاولة السابقة (إن وجدت):
{verification_feedback if verification_feedback else "لا توجد محاولة سابقة."}

إذا كانت هناك ملاحظات رفض، أعد كتابة المحتوى بالكامل مع إزالة أو تصحيح الادعاءات المرفوضة فقط، ولا تحاول الالتفاف على التحقق أو تغيير صياغة الادعاء دون تغيير معناه. إذا تعذر تقديم حقيقة علمية مدعومة مباشرة، اختر حقيقة علمية أخرى يمكن دعمها أو غيّر الفكرة العلمية إلى ادعاء أضيق قابل للتحقق.

العناوين والموضوعات المنشورة مؤخرًا والتي يجب تجنب تكرارها أو إعادة صياغتها:
{recent_topics_text}

اختر فكرة جديدة ومختلفة جوهريًا عن الموضوعات السابقة، وليس مجرد عنوان مختلف لنفس الفكرة.

الهدف:
إنشاء فيديو قصير مدته من 40 إلى 60 ثانية،
يجذب الانتباه ويشجع المشاهد على التفاعل،
مع الحفاظ على الدقة والمصداقية.

قواعد إلزامية:

أولاً: قواعد المحتوى العامة
- ابدأ بخطاف قوي خلال أول ثانيتين.
- استخدم لغة عربية سهلة ومشوقة.
- لا تستخدم معلومات مختلقة على أنها حقائق.
- تجنب الأفكار المكررة والمستهلكة.
- لا تستخدم عناوين مضللة لا يعكسها المحتوى.
- اجعل النهاية قوية وتدفع المشاهد للتعليق.

ثانياً: حسب نوع المحتوى

إذا كان المحتوى حقيقة علمية:
- استخدم حقائق علمية موثوقة فقط.
- لا تكرر الخرافات العلمية المنتشرة.
- لا تقدم فرضية أو نظرية باعتبارها حقيقة مثبتة.
- أضف اسم مصدر علمي موثوق ورابطه إن كنت متأكداً منه.
- لا تخترع أسماء أبحاث أو روابط أو مراجع.
- إذا لم تستطع التأكد من المعلومة، اختر معلومة أخرى.
- أضف تنبيهاً إذا كانت الأدلة العلمية غير حاسمة.

إذا كان المحتوى لغزاً بصرياً:
- أنشئ لغزاً له حل منطقي واضح.
- اجعل الصورة أو المشهد قابلاً للتنفيذ بصرياً.
- لا تجعل الحل يعتمد على خداع غير عادل للمشاهد.

إذا كان المحتوى موقفاً صعباً:
- قدم اختيارين صعبين ومقنعين.
- اجعل لكل اختيار نتيجة مختلفة.
- لا تفرض إجابة صحيحة واحدة.

إذا كان المحتوى تحقيقاً تفاعلياً:
- اجعل التحقيق خيالياً بالكامل.
- وضح أنه سيناريو خيالي وليس حادثة حقيقية.
- قدم أدلة مترابطة ومنطقية.
- اجعل المشاهد يحاول اكتشاف الحل.

ثالثاً: جودة الإنتاج
- قسم الفيديو إلى مشاهد واضحة.
- حدد وصفاً بصرياً دقيقاً لكل مشهد.
- حدد النص الذي سيظهر على الشاشة.
- حدد المؤثرات الصوتية المناسبة.
- اجعل المشاهد متوافقة مع بعضها بصرياً.
- لا تقترح ظهور مقدم أو شخص يتحدث أمام الكاميرا.

رابعاً: راجع عملك قبل الإخراج
- راجع المعلومات والادعاءات.
- احذف أي ادعاء غير مؤكد.
- تأكد أن النص مناسب لمدة الفيديو.
- تأكد أن النهاية مرتبطة ببداية القصة.

اكتب النتيجة بالتنسيق التالي:

العنوان:

نوع المحتوى:

فكرة الفيديو:

النص الصوتي:

المشاهد:
لكل مشهد اكتب:
- التوقيت التقريبي
- الوصف البصري
- النص الظاهر على الشاشة
- المؤثر الصوتي

سؤال التفاعل:

وصف المنشور:

الهاشتاجات:

المصادر والمراجع:
- اذكر المصادر المستخدمة للحقائق العلمية فقط.
- لا تخترع أي مصدر أو رابط.
- إذا لم توجد حقيقة علمية في الفيديو، اكتب: لا ينطبق.
"""


client = genai.Client(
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

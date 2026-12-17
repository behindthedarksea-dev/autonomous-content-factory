import os
import re
import time
from datetime import datetime, timezone
from google import genai
from content_format import normalize_scene_headings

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
أنشئ حزمة فيديو لا تتجاوز مدتها دقيقتين ونصف إطلاقاً (150 ثانية كحد أقصى).
نوع اليوم: {category}

قواعد:
- اكتب النص الصوتي باللغة العربية الفصحى المعاصرة، وليس باللهجة المصرية أو أي لهجة عامية.\n- شكّل النص الصوتي تشكيلًا صحيحًا ومناسبًا للنطق على كل كلمة، بما يشمل الحركات داخل الكلمات وأواخرها عند الحاجة، وتجنب التشكيل العشوائي أو الخاطئ.\n- اجعل الأسلوب فصيحًا طبيعيًا وسهل الاستماع، دون مقدم يظهر أمام الكاميرا.
- خطاف صادم/فضولي في أول 3 ثوانٍ، وتصاعد مستمر، وسؤال تفاعلي في المنتصف، ونهاية تشجع التعليقات.
- النص الصوتي بين 300 و330 كلمة عربية فعلية، والهدف 315 كلمة. هذا شرط أساسي لا يجوز اختصاره. اكتب النص في 6 فقرات متتابعة، كل فقرة من 50 إلى 55 كلمة تقريبًا، ليكون المجموع 300 إلى 330 كلمة. لا تكتفِ بملخص أو نص قصير، ولا تطِل بالحشو أو التكرار. اجعل كل فقرة تضيف حدثًا أو معلومة أو تصعيدًا جديدًا.
- قسم النص الصوتي إلى فقرات طبيعية دون عناوين أو أرقام أو توقيتات أو أرقام مشاهد. ممنوع تماماً إدراج أي صيغة وقت مثل (00:00 - 00:20) داخل النص الصوتي؛ التوقيتات مكانها قسم المشاهد فقط.
- ابدأ بجملة فصحى واضحة وجذابة وسهلة النطق، وتجنب الكلمات المعقدة أو غير المألوفة. راجع الإملاء والتشكيل جيدًا قبل إخراج النص، خصوصًا أول جملتين، ولا تكرر الحروف بالخطأ.\n- يجب أن يحتوي النص الصوتي على التشكيل العربي الصحيح في 100% على الأقل من كلماته.
- لا تقدم الخيال على أنه حقيقة. اكتب بوضوح "قصة خيالية" عند استخدامه.
- في الحقائق التاريخية/العلمية/النفسية لا تخترع أرقامًا أو مصادر أو نتائج؛ إذا لم تكن متأكدًا حوّل الفكرة إلى سؤال أو رأي أو سيناريو افتراضي.
- ابتعد عن الأفكار العامة المكررة، واجعل السؤال النهائي محددًا ويقسم الآراء.
- قسم الفيديو إلى 7 مشاهد متتابعة تغطي مدة الفيديو كاملة (150 ثانية)، مع توقيت بداية ونهاية واضح لكل مشهد وبلا فجوات أو تداخل. استخدم هذه التوقيتات حرفيًا: المشهد 1 (00:00-00:21): المشهد 2 (00:21-00:43): المشهد 3 (00:43-01:04): المشهد 4 (01:04-01:26): المشهد 5 (01:26-01:47): المشهد 6 (01:47-02:09): المشهد 7 (02:09-02:30):. لا تستخدم Scene أو أي صيغة إنجليزية. تحت كل عنوان اكتب وصفًا بصريًا محددًا يطابق الحدث الذي يُحكى في هذا الجزء، وحركة مناسبة، ونص الشاشة، والمؤثر الصوتي. اجعل كل مشهد يمثل الجزء المقابل من النص الصوتي، ولا تقدّم حدثًا بصريًا قبل أن يصل السرد إليه.
- حافظ على تناسق الشخصية والألوان بين المشاهد.
- اقترح موسيقى خلفية ومؤثرات، ووصف منشور و5-8 هاشتاجات.

اكتب النص الصوتي بالعربية الفصحى المشكولة فقط، واكتب بقية عناصر الحزمة بالعربية الواضحة. لا تستخدم الإنجليزية إلا عند الحاجة في الهاشتاجات. أخرج بالتنسيق التالي حرفيًا:
العنوان:
نوع المحتوى:
هل القصة خيالية؟:
فكرة الفيديو:
النص الصوتي:
(النص كاملًا)
المشاهد:
المشهد 1 (00:00-00:21):
الوصف البصري:
الحركة:
نص الشاشة:
المؤثر الصوتي:
... أكمل حتى المشهد 7 (02:09-02:30)
الموسيقى:
سؤال التفاعل:
وصف المنشور:
الهاشتاجات:
ملاحظات الإنتاج:
"""

output = ""
retry_prompt = prompt
for attempt in range(7):
    try:
        result = client.interactions.create(model="gemini-3.5-flash-lite", input=retry_prompt)
        output = normalize_scene_headings((result.output_text or "").strip())
        if len(output) < 1200:
            raise RuntimeError(f"Generated package too short ({len(output)} chars)")
        arabic_chars = sum(1 for char in output if 0x0600 <= ord(char) <= 0x06FF)
        scene_numbers = set(re.findall(r"المشهد\s*(\d+)", output))
        if arabic_chars < 300:
            raise RuntimeError(f"Generated package is not sufficiently Arabic ({arabic_chars} Arabic characters)")
        if sorted(int(n) for n in scene_numbers) != list(range(1, 8)):
            raise RuntimeError(f"Generated package must contain exactly scenes 1-7; found {sorted(scene_numbers)}")
        narration_match = re.search(r"النص الصوتي\s*:\s*(.*?)\n\s*المشاهد\s*:", output, flags=re.DOTALL)
        if not narration_match:
            raise RuntimeError("Generated package is missing its narration section")
        narration = re.sub(r"^\(النص كاملًا\)\s*", "", narration_match.group(1).strip())
        narration = re.sub(r"[\(（]?\s*\d{1,2}:\d{2}\s*[-–—]\s*\d{1,2}:\d{2}\s*[\)）]?\s*", "", narration)
        narration = narration.replace("يححصلك", "يحصل لك")
        narration_words = len(narration.split())
        arabic_words = [word for word in narration.split() if any(0x0600 <= ord(char) <= 0x06FF for char in word)]
        vocalized_words = [word for word in arabic_words if any(0x064B <= ord(char) <= 0x065F or ord(char) == 0x0670 for char in word)]
        vocalization_ratio = len(vocalized_words) / max(1, len(arabic_words))
        if vocalization_ratio < 0.98:
            raise RuntimeError(f"Fusha narration must be vocalized on at least 98% of words (aim for 100%); found {vocalization_ratio:.0%}")
        if not 300 <= narration_words <= 330:
            raise RuntimeError(f"Narration must contain 300-330 spoken words; found {narration_words}")
        if re.search(r"[0-9٠-٩۰-۹]", narration):
            raise RuntimeError("Narration contains digits; timestamps and numerals are not allowed in spoken text")
        output = output[:narration_match.start(1)] + narration + output[narration_match.end(1):]
        break
    except Exception as error:
        print(f"Generation attempt {attempt + 1} failed: {error}")
        if attempt == 6:
            raise
        retry_prompt = prompt + f"\n\nتعليمات تصحيح إلزامية للمحاولة التالية: فشل التحقق السابق بسبب: {error}. أعد إنشاء الحزمة كاملة من البداية، ولا تكرر الخطأ. لا تختصر النص الصوتي. يجب أن يكون النص بين 300 و330 كلمة عربية فعلية، والهدف 315 كلمة. قسّم النص إلى 6 فقرات، في كل فقرة 50 إلى 55 كلمة تقريبًا. إذا كان النص أقصر من 300 كلمة فأضف أحداثًا وتفاصيل جديدة مرتبطة بالفكرة حتى يصل إلى العدد المطلوب، دون حشو أو تكرار. اكتب عناوين المشاهد السبعة كلّها حرفيًا، كل عنوان في سطر مستقل وبالترتيب: المشهد 1 (00:00-00:21): ثم المشهد 2 (00:21-00:43): ثم المشهد 3 (00:43-01:04): ثم المشهد 4 (01:04-01:26): ثم المشهد 5 (01:26-01:47): ثم المشهد 6 (01:47-02:09): ثم المشهد 7 (02:09-02:30):. لا تحذف أي مشهد ولا تدمج مشهدين. راجع عدد الكلمات وعناوين المشاهد بنفسك قبل إخراج الإجابة.\n"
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

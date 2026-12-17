import os
import re
import time
from datetime import datetime, timezone
from google import genai
from content_format import normalize_scene_headings
from content_quality import has_complete_logic_audit

API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing")

client = genai.Client(api_key=API_KEY)
categories = [
    "لغز تفاعلي بصري يختلف حوله المشاهدون",
    "قصة غامضة متداولة مع سؤال هل هي حقيقية أم مبالغ فيها",
    "موقف أخلاقي صعب واختياران يثيران الجدل",
    "قصة رعب أو غموض خيالية ومعلنة بوضوح",
    "قضية غريبة أو رواية غير محسومة مع عرض ما هو معروف وما هو غير مؤكد",
    "اختبار ذكاء أو فزورة تحتاج إلى تخمين الجمهور"
]
today = datetime.now(timezone.utc)
category = categories[today.timetuple().tm_yday % len(categories)]

prompt = f"""
أنت مدير إبداعي لقناة عربية هدفها زيادة التعليقات والمشاركات والمتابعين.
أنشئ حزمة فيديو لا تتجاوز مدتها دقيقتين ونصف إطلاقاً (150 ثانية كحد أقصى).
نوع اليوم: {category}

قيود الحبكة الإلزامية:
- اختر لغزًا واحدًا بسيطًا يمكن فهمه من أول استماع، في مكان واحد، وبحد أقصى شخصيتين أساسيتين.
- استخدم ثلاثة تلميحات واضحة فقط؛ يجب أن يفسر الحل النهائي كل تلميح تفسيرًا مباشرًا، دون قفزة منطقية أو معلومة جديدة في اللحظة الأخيرة.
- اجعل سبب كل حدث ونتيجته واضحين. إذا تعذر شرح حدث بجملة بسيطة، احذفه.
- تجنب تمامًا الأرقام الرومانية، والألغاز المبنية على قراءة الساعة أو حساب الدقائق والثواني، والعد التنازلي، والانتقال المفاجئ بين أماكن أو أزمنة.
- لا تستخدم حبكات غرق الطاقم أو الاختفاء تحت الماء أو الأبواب المغلقة تحت البحر؛ اختر موقفًا يوميًا أو مكانًا مألوفًا يمكن تفسيره بوضوح.
- استخدم كلمات عربية شائعة وجملًا قصيرة طبيعية. لا تخترع أسماء أشياء أو أوصافًا تقنية أو تراكيب شعرية مبهمة.
- قبل التسليم، اختبر الحل بهذه الطريقة: اكتب ذهنيًا كيف يفسر كل تلميح على حدة، وتأكد أن المشاهد يستطيع توقع الحل من المعلومات السابقة للكشف.
- يجب أن يكون اللغز قابلًا للحل من النص نفسه، لا من معلومة يعرفها الراوي وحده. لا تجعل علامة واحدة تحتمل تفسيرات كثيرة ثم تعتبرها دليلًا قاطعًا.
- يجب أن تكون هناك إجابة واحدة راجحة بوضوح. اذكر الأدلة الثلاثة داخل السرد قبل كشف الإجابة، ولا تضف بعد الكشف معلومة جديدة تنقذ الحبكة.
- افصل بين الملاحظة والاستنتاج: اذكر ما شاهده أو سمعه البطل أولًا، ثم وضّح لماذا يستبعد ذلك الاحتمالات الأخرى. لا تستخدم استنتاجات من نوع غياب الشيء يثبت سببًا بعينه.
- إذا كان الحل يعتمد على كلمة أو أداة أو عادة، عرّفها للمشاهد قبل الحل. استخدم أسماء الأشياء الشائعة بدقة، ولا تستبدل اسم الشيء باسم قريب منه.
- قبل النص الصوتي، أضف قسمًا بعنوان (مخطط الحل للمراجعة فقط) يتضمن الإجابة النهائية وثلاثة أدلة مقتبسة حرفيًا من النص الصوتي، ثم تفسيرًا مباشرًا لكل دليل. يجب أن تظهر الأدلة الثلاثة في السرد قبل لحظة الكشف، ولا يُقرأ هذا القسم صوتيًا.

قواعد:
- اكتب النص الصوتي باللغة العربية الفصحى المعاصرة، وليس باللهجة المصرية أو أي لهجة عامية.\n- شكّل النص الصوتي تشكيلًا صحيحًا ومناسبًا للنطق على كل كلمة، بما يشمل الحركات داخل الكلمات وأواخرها عند الحاجة، وتجنب التشكيل العشوائي أو الخاطئ.\n- اجعل الأسلوب فصيحًا طبيعيًا وسهل الاستماع، دون مقدم يظهر أمام الكاميرا.
- ابنِ قصة لها حبكة واضحة: خطاف قوي في أول 3 ثوانٍ، ثم لغز محدد، ثم 3 تلميحات متدرجة، ثم كشف أو مفاجأة منطقية في النهاية. لا تكتفِ بوصف أجواء غامضة عامة.
- اجعل كل فقرة تحرّك القصة إلى الأمام وتضيف معلومة أو قرارًا أو خطرًا جديدًا؛ امنع إعادة الفكرة نفسها بصيغ مختلفة.
- أضف تفصيلة صغيرة قابلة للملاحظة (رمز، رقم، صوت، أثر أو تناقض) تعود أهميتها في النهاية، واجعل المشاهد قادرًا على تخمين الحل قبل الكشف.
- راجع السببية بدقة: لا تستنتج أن غياب أثرٍ ما يثبت سببًا لا يلزم عنه؛ فعدم استخدام سترات النجاة مثلًا لا يثبت أن البحارة لم يحتاجوا إليها. اجعل كل استنتاج مدعومًا بما ورد فعلًا في القصة.
- راجع اتساق الأرقام والأزمنة: لا تجعل رقمًا يتحول في النهاية إلى عدد ثوانٍ متبقية أو عدٍّ تنازلي إلا إذا ظهر مؤقّت أو بدأ العد بوضوح في وقت سابق، وكان الزمن المتبقي متوافقًا مع الأحداث. لا تخلط بين وقت الساعة والمدة المنقضية.
- يجب أن يقود كل تلميح إلى الكشف النهائي؛ احذف أي تفصيلة لا يفسرها الحل، ولا تضف معلومة حاسمة في آخر جملة من دون تمهيد. حافظ على اتساق عدد الشخصيات والأحداث والأماكن من أول القصة إلى آخرها.
- قبل التسليم، أعد قراءة النص كمدقق عربي: استبدل التراكيب الغريبة أو المترجمة حرفيًا بتعبير فصيح طبيعي وسهل، وتحقق من سلامة النحو والمعنى والتشكيل، خصوصًا أول جملتين وكل نص شاشة. لا تستخدم مفردة نادرة لمجرد إكمال الوزن.
- لا تضع طلب الاشتراك أو المتابعة داخل النص الصوتي؛ اجعل الدعوة للتعليق جزءًا طبيعيًا من سؤال النهاية، ويمكن ذكر الاشتراك مرة واحدة في وصف المنشور فقط.
- النص الصوتي بين 300 و330 كلمة عربية فعلية، والهدف 315 كلمة. هذا شرط أساسي لا يجوز اختصاره. اكتب النص في 6 فقرات متتابعة، كل فقرة من 50 إلى 55 كلمة تقريبًا، ليكون المجموع 300 إلى 330 كلمة. لا تكتفِ بملخص أو نص قصير، ولا تطِل بالحشو أو التكرار. اجعل كل فقرة تضيف حدثًا أو معلومة أو تصعيدًا جديدًا.
- قسم النص الصوتي إلى فقرات طبيعية دون عناوين أو أرقام أو توقيتات أو أرقام مشاهد. ممنوع تماماً إدراج أي صيغة وقت مثل (00:00 - 00:20) داخل النص الصوتي؛ التوقيتات مكانها قسم المشاهد فقط.
- ابدأ بجملة فصحى واضحة وجذابة وسهلة النطق، وتجنب الكلمات المعقدة أو غير المألوفة. راجع الإملاء والتشكيل جيدًا قبل إخراج النص، خصوصًا أول جملتين، ولا تكرر الحروف بالخطأ.\n- يجب أن يحتوي النص الصوتي على التشكيل العربي الصحيح في 100% على الأقل من كلماته.
- اجعل الأولوية للتفاعل: الغموض، الألغاز، الروايات الغريبة، النظريات المتنافسة، والمواقف التي تجعل الجمهور يختلف في التعليقات.
- مسموح استخدام قصص وروايات متداولة أو غير محسومة، حتى لو كانت مصداقيتها محل شك؛ لكن لا تعرضها كحقيقة مؤكدة. استخدم صياغات طبيعية مثل "تقول الرواية المتداولة..." أو "لا يوجد تأكيد قاطع..." أو "يرى البعض أنها حقيقية بينما يشكك آخرون".
- ممنوع اختراع خبراء أو علماء أو مصادر أو دراسات أو اقتباسات أو أرقام ونسبتها إلى جهات حقيقية. لا تستخدم عبارات مثل "يؤكد الخبراء" أو "أثبت العلماء" إلا إذا كان هناك مصدر محدد موثوق مذكور بوضوح؛ والأفضل حذفها في المحتوى الترفيهي.
- إذا كانت القصة خيالية، فاذكر ذلك بوضوح في خانة التصنيف، ولا تناقضه لاحقًا بعبارات توحي أنها واقعة حقيقية أو بسؤال "هل هي حقيقية؟". اجعل سؤال التفاعل عن تفسير اللغز أو اختيار الشخصية أو توقع النهاية.
- إذا كانت رواية متداولة غير مؤكدة، فقل ذلك بوضوح ولا تخلطها بالخيال المتعمد. حافظ على تصنيف واحد متسق من البداية إلى النهاية.
- اجعل كل نص شاشة قصيرًا وصحيح الإملاء، وراجعه كلمةً كلمةً؛ لا تستخدم كلمات غير مفهومة أو أخطاء مثل "أضوار".
- لا تجعل التحقق الصارم من كل تفصيلة شرطًا لنجاح المحتوى؛ المهم أن يكون الفرق واضحًا بين الحقيقة المؤكدة، والرواية المتداولة، والتخمين، والخيال.
- اختم بسؤال واحد محدد قابل للإجابة ويشجع الاختلاف: ما تفسير العلامة الغامضة؟ أي احتمال ترجحه ولماذا؟ أو ماذا كنت ستفعل مكان الشخصية؟ لا تطرح أسئلة متناقضة مع تصنيف القصة.
- لا تقدم نصائح طبية أو تشخيصات، ولا تخترع ادعاءات علاجية أو تحريضية.
- ابتعد عن الأفكار العامة المكررة، واجعل السؤال النهائي محددًا ويقسم الآراء. لا تكرر طلب الاشتراك أو التعليق في أكثر من موضع.
- قسم الفيديو إلى 7 مشاهد متتابعة تغطي مدة الفيديو كاملة (150 ثانية)، مع توقيت بداية ونهاية واضح لكل مشهد وبلا فجوات أو تداخل. استخدم هذه التوقيتات حرفيًا: المشهد 1 (00:00-00:21): المشهد 2 (00:21-00:43): المشهد 3 (00:43-01:04): المشهد 4 (01:04-01:26): المشهد 5 (01:26-01:47): المشهد 6 (01:47-02:09): المشهد 7 (02:09-02:30):. لا تستخدم Scene أو أي صيغة إنجليزية. تحت كل عنوان اكتب وصفًا بصريًا محددًا يطابق الحدث الذي يُحكى في هذا الجزء، وحركة مناسبة، ونص الشاشة، والمؤثر الصوتي. اجعل كل مشهد يمثل الجزء المقابل من النص الصوتي، ولا تقدّم حدثًا بصريًا قبل أن يصل السرد إليه.
- حافظ على تناسق الشخصية والألوان بين المشاهد. يجب أن يظهر اللون الأزرق الكحلي الداكن بوضوح في كل مشهد من المشاهد السبعة دون استثناء، ويكون عنصرًا مرئيًا أساسيًا لا مجرد تلوين خفيف. اجعل لوحة الألوان: نحو 70% أسود وظلال شبه سوداء، 20% أزرق كحلي داكن واضح لمياه البحر أو أفق البحر أو انعكاساته، 8% ضباب رمادي فحمي، و2% ضوء أبيض بارد وخافت. حتى المشاهد الداخلية أو البرية يجب أن تتضمن البحر الكحلي بوضوح عبر نافذة أو أفق بعيد أو انعكاس ماء. امنع الإضاءة الذهبية والصفراء والبرتقالية والدافئة والألوان المشبعة.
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

def extract_narration(package):
    match = re.search(r"النص الصوتي\s*:\s*(.*?)\n\s*المشاهد\s*:", package, flags=re.DOTALL)
    if not match:
        raise RuntimeError("Generated package is missing its narration section")
    narration = re.sub(r"^\(النص كاملًا\)\s*", "", match.group(1).strip())
    narration = re.sub(r"[\(（]?\s*\d{1,2}:\d{2}\s*[-–—]\s*\d{1,2}:\d{2}\s*[\)）]?\s*", "", narration)
    return match, narration

def narration_metrics(narration):
    words = narration.split()
    arabic_words = [word for word in words if any(0x0600 <= ord(char) <= 0x06FF for char in word)]
    vocalized = [word for word in arabic_words if any(0x064B <= ord(char) <= 0x065F or ord(char) == 0x0670 for char in word)]
    ratio = len(vocalized) / max(1, len(arabic_words))
    return len(words), ratio

# Generate the complete package, but do not repeatedly regenerate good scenes
# just because the narration word count needs a small correction.
for attempt in range(3):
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
        narration_match, narration = extract_narration(output)
        if re.search(r"[0-9٠-٩۰-۹]", narration):
            raise RuntimeError("Narration contains digits; timestamps and numerals are not allowed in spoken text")
        break
    except Exception as error:
        print(f"PACKAGE GENERATION ATTEMPT {attempt + 1} FAILED: {error}")
        if attempt == 2:
            raise
        retry_prompt = prompt + f"\n\nأصلح الخطأ التالي فقط مع إعادة الحزمة كاملة: {error}. التزم بعناوين المشاهد السبعة حرفيًا وبالترتيب، ولا تضع توقيتات داخل النص الصوتي."

# Repair only the narration. This keeps the already-generated story package and
# scene plan stable while correcting length/diacritics in a focused request.
for repair_attempt in range(5):
    narration_match, narration = extract_narration(output)
    word_count, vocalization_ratio = narration_metrics(narration)
    if 300 <= word_count <= 330 and vocalization_ratio >= 0.95:
        break

    if word_count < 300:
        length_instruction = "النص أقصر من المطلوب. وسّعه إلى 310-320 كلمة فعلية بإضافة أحداث وتفاصيل جديدة مفيدة، دون حشو أو تكرار."
    elif word_count > 330:
        length_instruction = "النص أطول من المطلوب. احذف منه ما لا يقل عن 15 كلمة فعلية، واستهدف 305-315 كلمة لا 330 أو أكثر. احذف التكرار والتفاصيل الثانوية فقط، مع الحفاظ على الخطاف والتصاعد والسؤال والنهاية. راجع عدد الكلمات قبل إخراج النص وتأكد أنه لا يتجاوز 320 كلمة."
    else:
        length_instruction = "عدد الكلمات مناسب، لكن التشكيل ناقص. أعد كتابة النص نفسه مع تشكيل صحيح وواضح لكل كلمة عربية."

    repair_prompt = f"""
أنت محرر نصوص صوتية عربية محترف. أصلح النص الصوتي التالي فقط.
{length_instruction}
اكتب بالعربية الفصحى الطبيعية، وشكّل كل كلمة عربية تشكيلًا صحيحًا قدر الإمكان، ولا تغيّر الفكرة أو تضف أرقامًا أو توقيتات.
أخرج النص الصوتي وحده في ست فقرات طبيعية، دون عنوان أو شرح أو علامات تعداد.
يجب أن يكون العدد النهائي بين 300 و330 كلمة عربية مفصولة بمسافات.
النص الحالي:
{narration}
"""
    repaired = client.interactions.create(model="gemini-3.5-flash-lite", input=repair_prompt)
    repaired_text = (repaired.output_text or "").strip()
    repaired_text = re.sub(r"^(?:النص الصوتي\s*:\s*)", "", repaired_text)
    repaired_words, repaired_ratio = narration_metrics(repaired_text)
    print(f"NARRATION REPAIR {repair_attempt + 1}: words={repaired_words}, vocalization={repaired_ratio:.1%}")

    if re.search(r"[0-9٠-٩۰-۹]", repaired_text):
        print("Narration repair rejected: digits found.")
        continue

    # Keep the best candidate; a repair can overshoot the requested length.
    old_score = max(0, 300 - word_count, word_count - 330) + max(0.0, 0.95 - vocalization_ratio) * 100
    new_score = max(0, 300 - repaired_words, repaired_words - 330) + max(0.0, 0.95 - repaired_ratio) * 100
    if new_score < old_score:
        output = output[:narration_match.start(1)] + repaired_text + output[narration_match.end(1):]
        print("Narration repair accepted: score improved.")
    else:
        print("Narration repair rejected: score did not improve.")

narration_match, narration = extract_narration(output)
narration_words, vocalization_ratio = narration_metrics(narration)
if not 300 <= narration_words <= 330:
    raise RuntimeError(f"Narration must contain 300-330 spoken words after focused repairs; found {narration_words}")
if vocalization_ratio < 0.95:
    raise RuntimeError(f"Fusha narration vocalization must be at least 95% after focused repairs; found {vocalization_ratio:.1%}")
if re.search(r"[0-9٠-٩۰-۹]", narration):
    raise RuntimeError("Narration contains digits; timestamps and numerals are not allowed in spoken text")
print(f"NARRATION PASSED: {narration_words} words; vocalization={vocalization_ratio:.1%}")

# Narration repairs can change wording. Refresh the internal audit against the
# final narration so every quoted clue is copied verbatim from what viewers hear.
audit_section = re.search(
    r"مخطط الحل للمراجعة فقط\s*:\s*(.*?)\n\s*النص الصوتي\s*:",
    output,
    flags=re.DOTALL,
)
if not audit_section:
    raise RuntimeError("Generated package is missing its internal logic-audit section")

audit_updated = False
for audit_attempt in range(3):
    audit_prompt = f"""
أنت مدقق ألغاز. حدّث مخطط الحل فقط ليتوافق مع النص الصوتي النهائي أدناه.
اكتب إجابة نهائية واحدة وثلاثة أدلة واضحة.
شرط حاسم: كل دليل يجب أن يكون اقتباسًا حرفيًا متصلًا من النص الصوتي، بنفس الكلمات والترتيب، دون إعادة صياغة أو تغيير أي حرف. اختر ثلاثة اقتباسات مختلفة، كل واحد لا يقل عن أربع كلمات، وتظهر قبل كشف الحل.
لا تخترع دليلًا ولا تضف معلومة غير موجودة في النص.
أخرج أربعة أسطر فقط بهذا التنسيق، دون مقدمة أو علامات Markdown:
الإجابة النهائية: [الإجابة]
الدليل الأول: [اقتباس حرفي]
الدليل الثاني: [اقتباس حرفي]
الدليل الثالث: [اقتباس حرفي]

النص الصوتي النهائي:
{narration}
"""
    audit_response = client.interactions.create(model="gemini-3.5-flash-lite", input=audit_prompt)
    audit_text = (audit_response.output_text or "").strip()
    candidate = output[:audit_section.start(1)] + audit_text + output[audit_section.end(1):]
    passed, audit_issues = has_complete_logic_audit(candidate, narration)
    if passed:
        output = candidate
        audit_updated = True
        print("LOGIC AUDIT PASSED: all three clues match the final narration verbatim.")
        break
    print(f"LOGIC AUDIT REPAIR {audit_attempt + 1} REJECTED: {'; '.join(audit_issues)}")

if not audit_updated:
    raise RuntimeError("Could not produce three verbatim logic-audit clues matching the final narration")

os.makedirs("content", exist_ok=True)
filename = today.strftime("content/%Y-%m-%d.md")
with open(filename, "w", encoding="utf-8") as f:
    f.write("# حزمة محتوى Behind The Dark Sea\n\n")
    f.write(f"**تاريخ الإنشاء:** {today.isoformat()}\n")
    f.write(f"**المدة المستهدفة:** 150 ثانية\n")
    f.write(f"**الفئة:** {category}\n\n")
    f.write(output + "\n")
print(f"SUCCESS: {filename}")

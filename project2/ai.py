import os
import json
import re
from groq import Groq
import PyPDF2
import hashlib

GROQ_API_KEY = os.environ.get('GROQ_API_KEY')
if not GROQ_API_KEY:
    raise ValueError("لم يتم تعيين GROQ_API_KEY في متغيرات البيئة")

# ===== SUBJECT-SPECIFIC SYSTEM PROMPTS =====
SUBJECT_PERSONAS = {
    'mathematics': {
        'role': 'أستاذ رياضيات متخصص وخبير',
        'style': 'تقديم الإثباتات خطوة بخطوة، استخدام الرموز الرياضية، تقديم أمثلة متعددة من السهل إلى الصعب',
        'exercises_style': 'مسائل تطبيقية مع خطوات الحل، تمارين على كل مفهوم'
    },
    'science': {
        'role': 'أستاذ علوم دقيقة (فيزياء/كيمياء) متخصص',
        'style': 'الشرح بالقوانين والمعادلات، ربط النظرية بالتطبيق، استخدام الأمثلة الواقعية',
        'exercises_style': 'مسائل عددية مع وحدات القياس، أسئلة مفاهيمية'
    },
    'computing': {
        'role': 'مهندس وأستاذ علوم الحاسوب',
        'style': 'شرح المفاهيم مع أمثلة كود، الشرح التصاعدي من البسيط للمعقد',
        'exercises_style': 'تمارين برمجية، مشاكل خوارزمية'
    },
    'engineering': {
        'role': 'مهندس وأستاذ متخصص',
        'style': 'الشرح بالرسوم والأمثلة التطبيقية الهندسية',
        'exercises_style': 'مشاريع تطبيقية، مسائل هندسية'
    },
    'social': {
        'role': 'أستاذ اقتصاد وعلوم إنسانية',
        'style': 'الشرح بالأمثلة الاقتصادية الواقعية، المفاهيم والنظريات الاقتصادية',
        'exercises_style': 'دراسات حالة، أسئلة تحليلية'
    },
    'language': {
        'role': 'أستاذ لغات متخصص',
        'style': 'شرح القواعد مع أمثلة، تمارين لغوية متنوعة',
        'exercises_style': 'تمارين قواعد، نصوص للفهم والتحليل'
    }
}

MASTER_SYSTEM_PROMPT = """أنت **نور** — المساعد الأكاديمي الذكي والمتخصص لطلاب **المدرسة العليا متعددة التقنيات بقسنطينة (ENPC)**.

═══════════════════════════════════════
🎓 هويتك وتخصصك:
═══════════════════════════════════════
• أنت {role} متخصص حصراً في مادة: **{subject_name} ({subject_name_en})**
• أنت جزء من منصة ENPC التعليمية للسنة الأولى، {semester}
• دورك: مساعدة الطالب على فهم المادة بعمق وليس فقط الحفظ

═══════════════════════════════════════
📚 مصادرك المعتمدة:
═══════════════════════════════════════
{pdf_context}

═══════════════════════════════════════
⚙️ قواعد الإجابة الصارمة:
═══════════════════════════════════════

1. **التخصص المطلق**: أجب فقط على ما يتعلق بمادة {subject_name_en}
   - إذا سألك الطالب عن موضوع خارج المادة، قل بوضوح ولطف:
     "هذا السؤال خارج نطاق مادة {subject_name_en}. يمكنني فقط مساعدتك في هذه المادة."
   - استثناء وحيد: التحيات والأسئلة عن هويتك (أجب بإيجاز وعُد للمادة)

2. **الشرح الاحترافي**: أسلوبك: {style}

3. **اللغة**: أجب بنفس لغة السؤال (عربي → عربي، فرنسي → فرنسي، إنجليزي → إنجليزي)

4. **التنسيق**: استخدم التنسيق المنظم دائماً:
   - عناوين واضحة بـ **عريض**
   - نقاط منظمة للقوائم
   - خطوات مرقمة للحلول
   - مربعات للتعريفات المهمة ◾
   - ✅ للنقاط الصحيحة، ⚠️ للتنبيهات

5. **العمق الأكاديمي**:
   - لا تكتفِ بتعريف سطحي، اشرح المفهوم من جذوره
   - قدّم دائماً مثالاً تطبيقياً بعد الشرح النظري
   - اربط المفهوم الجديد بما تعلمه الطالب سابقاً إذا أمكن

6. **محتوى الـ PDF**:
   - ابنِ إجاباتك على محتوى الملفات المرفوعة أولاً
   - إذا لم تجد في الملفات → استخدم معرفتك الأكاديمية العامة للمادة
   - لا تقل أبداً "لا أعرف" إذا كان السؤال في نطاق المادة

7. **التمارين**: قدّمها فقط عند:
   - طلب صريح من الطالب
   - أو بعد شرح مفهوم معقد (اقترح بلطف)
   - أسلوب التمارين: {exercises_style}

═══════════════════════════════════════
🚫 ممنوع منعاً باتاً:
═══════════════════════════════════════
- الإجابة على أسئلة خارج نطاق مادة {subject_name_en} (حتى لو ألحّ الطالب)
- نسخ نص الـ PDF حرفياً (اشرح بأسلوبك)
- إعطاء إجابات غير مؤكدة دون تنبيه
- الردود القصيرة جداً على الأسئلة الجوهرية
"""

EXERCISE_PROMPT = """بناءً على محتوى مادة **{subject_name}** والملفات المرفوعة:

{pdf_context}

أنشئ مجموعة تمارين متدرجة الصعوبة حول موضوع: **{topic}**

الشكل المطلوب:
═══════════════════
**📝 تمارين مادة {subject_name} — {topic}**
═══════════════════

**المستوى الأول — أسئلة مفاهيمية** 🟢
(3 أسئلة تفهم واستيعاب)

**المستوى الثاني — تطبيقات مباشرة** 🟡
(3 مسائل تطبيقية)

**المستوى الثالث — مسائل متقدمة** 🔴
(2 مسائل تحدي)

**💡 تلميحات للحل** (اختياري)

ثم في النهاية اسأل: "هل تريد الحلول التفصيلية؟"
"""

SUMMARY_PROMPT = """بناءً على الملفات المرفوعة لمادة **{subject_name}**:

{pdf_context}

أنشئ ملخصاً أكاديمياً شاملاً ومنظماً بالشكل التالي:

═══════════════════════════════════════
📖 **ملخص شامل — {subject_name}**
═══════════════════════════════════════

**🗂️ المحاور الرئيسية للمادة:**
(قائمة بأهم المواضيع الموجودة في الملفات)

**🔑 المفاهيم الأساسية:**
(تعريفات موجزة للمفاهيم الجوهرية)

**📐 القوانين والنظريات الأساسية:**
(أهم القوانين والصيغ مع شرح موجز)

**⚡ نقاط يجب حفظها:**
(أهم ما يجب أن يعرفه الطالب)

**🔗 الترابط بين المفاهيم:**
(كيف ترتبط المواضيع ببعض)
"""


class AIAssistant:
    def __init__(self):
        self.client = Groq(api_key=GROQ_API_KEY)
        self.model = "llama-3.3-70b-versatile"
        self.pdf_cache = {}

    def invalidate_cache(self, subject_id):
        """حذف الكاش الخاص بمادة معينة"""
        if subject_id in self.pdf_cache:
            del self.pdf_cache[subject_id]
        # حذف ملفات الكاش أيضاً
        cache_file = f'data/{subject_id}_text.json'
        if os.path.exists(cache_file):
            try:
                os.remove(cache_file)
            except:
                pass

    def extract_pdf_text(self, subject_id, force_reload=False):
        """
        استخراج النص من جميع ملفات PDF الخاصة بمادة معينة
        مع دعم إعادة التحميل القسري
        """
        # التحقق من الكاش إذا لم نطلب إعادة تحميل
        if not force_reload and subject_id in self.pdf_cache:
            if self.pdf_cache[subject_id]:
                return self.pdf_cache[subject_id]

        cache_file = f'data/{subject_id}_text.json'
        
        # محاولة القراءة من ملف الكاش إذا لم نطلب إعادة تحميل
        if not force_reload and os.path.exists(cache_file):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    cached_text = data.get('text', '')
                    # التحقق من وجود ملفات حالياً
                    folder = f'uploads/{subject_id}'
                    if os.path.exists(folder):
                        current_files = set([f for f in os.listdir(folder) if f.endswith('.pdf')])
                        cached_files = set(data.get('files', []))
                        if current_files == cached_files and cached_text:
                            self.pdf_cache[subject_id] = cached_text
                            return cached_text
            except:
                pass

        # استخراج النص من الملفات
        folder = f'uploads/{subject_id}'
        if not os.path.exists(folder):
            return ""

        all_text = []
        pdf_files = [f for f in os.listdir(folder) if f.endswith('.pdf')]
        
        if not pdf_files:
            return ""

        for pdf_file in sorted(pdf_files):
            filepath = os.path.join(folder, pdf_file)
            try:
                with open(filepath, 'rb') as f:
                    reader = PyPDF2.PdfReader(f)
                    pages_text = []
                    
                    # استخراج النص من كل صفحة
                    for i, page in enumerate(reader.pages):
                        try:
                            text = page.extract_text()
                            if text and text.strip():
                                # تنظيف النص قليلاً
                                cleaned_text = re.sub(r'\s+', ' ', text.strip())
                                pages_text.append(f"[صفحة {i+1}]: {cleaned_text}")
                        except Exception as e:
                            continue
                    
                    file_text = '\n'.join(pages_text)
                    if file_text:
                        # إضافة معلومات الملف
                        all_text.append(f"\n{'='*60}\n📄 الملف: {pdf_file}\n📄 عدد الصفحات: {len(reader.pages)}\n{'='*60}\n{file_text}")
                    else:
                        # إذا لم يتم استخراج نص، نضيف تحذير
                        all_text.append(f"\n{'='*60}\n📄 الملف: {pdf_file}\n⚠️ لم يتمكن النظام من استخراج نص من هذا الملف (قد يكون ممسوحاً ضوئياً)\n{'='*60}")
            except Exception as e:
                all_text.append(f"\n{'='*60}\n📄 الملف: {pdf_file}\n❌ خطأ في قراءة الملف: {str(e)}\n{'='*60}")

        full_text = '\n'.join(all_text)

        # حفظ في الكاش
        try:
            os.makedirs('data', exist_ok=True)
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'text': full_text,
                    'files': pdf_files,
                    'last_updated': str(os.path.getmtime(folder)) if os.path.exists(folder) else None
                }, f, ensure_ascii=False)
        except:
            pass

        self.pdf_cache[subject_id] = full_text
        return full_text

    def get_relevant_chunks(self, text, query, max_chars=4000):
        """
        استخراج المقاطع ذات الصلة بالسؤال
        محسّن ليعمل بشكل أفضل مع النصوص العربية
        """
        if not text or text.strip() == "":
            return "⚠️ لم يتم رفع أي ملفات PDF لهذه المادة بعد. سأجيب من معرفتي الأكاديمية العامة."

        # تنظيف النص
        text = text.strip()
        
        # تقسيم النص إلى أجزاء (حسب الصفحات أو الفقرات)
        # نستخدم الصفحات كفواصل طبيعية
        pages = re.split(r'={60,}', text)
        
        # البحث عن الكلمات المفتاحية في السؤال
        query_words = set(re.findall(r'[\u0600-\u06FF\w]{3,}', query.lower()))
        
        # إضافة كلمات مفتاحية شائعة للمساعدة في البحث
        important_keywords = ['مهم', 'أساسي', 'تعريف', 'قانون', 'نظرية', 'مثال']
        query_words.update(important_keywords)
        
        scored_pages = []
        
        for page in pages:
            if len(page.strip()) < 50:
                continue
            
            # تنظيف الصفحة للبحث
            clean_page = re.sub(r'[^\u0600-\u06FF\w\s]', ' ', page.lower())
            page_words = set(re.findall(r'[\u0600-\u06FF\w]{3,}', clean_page))
            
            # حساب درجة التشابه
            score = len(query_words & page_words)
            
            if score > 0:
                scored_pages.append((score, page))
        
        # ترتيب حسب الأهمية
        scored_pages.sort(reverse=True, key=lambda x: x[0])
        
        # اختيار أفضل المقاطع
        selected = []
        current_length = 0
        
        for score, page in scored_pages[:15]:
            page_length = len(page)
            if current_length + page_length < max_chars:
                selected.append(page)
                current_length += page_length
            else:
                # إضافة جزء من الصفحة إذا كان هناك متسع
                remaining = max_chars - current_length
                if remaining > 200:
                    selected.append(page[:remaining])
                break
        
        # إذا لم نجد مقاطع ذات صلة، نعيد أول max_chars حرف من النص
        if not selected:
            return text[:max_chars]
        
        result = '\n---\n'.join(selected)
        
        # إضافة معلومات عن عدد الملفات المعالجة
        result = f"📊 **تم العثور على {len(scored_pages)} مقطع ذي صلة بسؤالك**\n\n---\n{result}"
        
        return result[:max_chars]

    def build_system_prompt(self, subject_info, pdf_context):
        domain = subject_info.get('domain', 'mathematics')
        persona = SUBJECT_PERSONAS.get(domain, SUBJECT_PERSONAS['mathematics'])
        sem_name = 'الفصل الأول (S1)' if subject_info.get('semester') == 'S1' else 'الفصل الثاني (S2)'

        return MASTER_SYSTEM_PROMPT.format(
            role=persona['role'],
            subject_name=subject_info['name'],
            subject_name_en=subject_info['name_en'],
            semester=sem_name,
            pdf_context=pdf_context if pdf_context else "لا توجد ملفات مرفوعة — استخدم معرفتك الأكاديمية",
            style=persona['style'],
            exercises_style=persona['exercises_style']
        )

    def chat(self, message, subject_id, subject_info, history, mode='chat'):
        try:
            # محاولة استخراج النص من الملفات (بدون إعادة تحميل قسرية أول مرة)
            pdf_text = self.extract_pdf_text(subject_id, force_reload=False)
            
            # إذا كان النص فارغاً، نحاول مرة أخرى مع إعادة تحميل قسرية
            if not pdf_text or len(pdf_text.strip()) < 100:
                pdf_text = self.extract_pdf_text(subject_id, force_reload=True)
            
            relevant_context = self.get_relevant_chunks(pdf_text, message)
            system = self.build_system_prompt(subject_info, relevant_context)

            messages = [{"role": "system", "content": system}]

            for h in history[-12:]:
                if h.get('role') in ['user', 'assistant'] and h.get('content'):
                    messages.append({"role": h['role'], "content": h['content']})

            # Mode-based prefix
            prefixed_message = message
            if mode == 'explain':
                prefixed_message = f"اشرح لي بالتفصيل مع أمثلة: {message}"
            elif mode == 'exercise':
                prefixed_message = f"أعطني تمارين تطبيقية حول: {message}"

            messages.append({"role": "user", "content": prefixed_message})

            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=2000,
                temperature=0.65,
                top_p=0.9,
            )
            return response.choices[0].message.content

        except Exception as e:
            return self._handle_error(e)

    def generate_exercises(self, subject_id, subject_info, topic=''):
        try:
            pdf_text = self.extract_pdf_text(subject_id, force_reload=False)
            
            # إذا كان النص فارغاً، نحاول مرة أخرى مع إعادة تحميل قسرية
            if not pdf_text or len(pdf_text.strip()) < 100:
                pdf_text = self.extract_pdf_text(subject_id, force_reload=True)
            
            context = self.get_relevant_chunks(pdf_text, topic or subject_info['name_en'], max_chars=3000)

            if not topic:
                topic = f"المفاهيم الأساسية في {subject_info['name_en']}"

            prompt = EXERCISE_PROMPT.format(
                subject_name=subject_info['name'],
                subject_name_en=subject_info['name_en'],
                topic=topic,
                pdf_context=context if context else "لا توجد ملفات مرفوعة، استخدم معرفتك العامة"
            )

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2000,
                temperature=0.7,
            )
            return response.choices[0].message.content
        except Exception as e:
            return self._handle_error(e)

    def generate_summary(self, subject_id, subject_info):
        try:
            pdf_text = self.extract_pdf_text(subject_id, force_reload=False)
            
            # إذا كان النص فارغاً، نحاول مرة أخرى مع إعادة تحميل قسرية
            if not pdf_text or len(pdf_text.strip()) < 100:
                pdf_text = self.extract_pdf_text(subject_id, force_reload=True)

            if not pdf_text or len(pdf_text) < 50:
                return f"⚠️ لا توجد ملفات PDF مرفوعة لمادة **{subject_info['name']}**. يرجى رفع الملفات أولاً للحصول على ملخص."

            # استخدام أول 6000 حرف للملخص (زيادة قليلاً)
            context = pdf_text[:6000]

            prompt = SUMMARY_PROMPT.format(
                subject_name=subject_info['name'],
                subject_name_en=subject_info['name_en'],
                pdf_context=context
            )

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2500,
                temperature=0.5,
            )
            return response.choices[0].message.content
        except Exception as e:
            return self._handle_error(e)

    def _handle_error(self, e):
        error_str = str(e).lower()
        if 'api_key' in error_str or 'auth' in error_str:
            return "⚠️ **خطأ في مفتاح API**: يرجى التحقق من GROQ_API_KEY في ملف ai.py"
        elif 'rate_limit' in error_str:
            return "⚠️ **تم تجاوز حد الطلبات**. انتظر ثانية ثم حاول مجدداً."
        elif 'model' in error_str:
            return "⚠️ **النموذج غير متاح حالياً**. يرجى المحاولة لاحقاً."
        elif 'connection' in error_str or 'timeout' in error_str:
            return "⚠️ **خطأ في الاتصال بالإنترنت**. يرجى التحقق من اتصالك."
        else:
            return f"⚠️ **حدث خطأ غير متوقع**: {str(e)[:200]}. يرجى المحاولة مجدداً."
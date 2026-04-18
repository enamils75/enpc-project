from flask import Flask, render_template, request, jsonify, send_from_directory
import os
import json
from ai import AIAssistant
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024
app.secret_key = 'enpc_constantine_2024_secret'

# ===== ENPC SUBJECTS STRUCTURE =====
SEMESTERS = {
    'S1': {
        'name': 'الفصل الأول',
        'name_en': 'Semester 1',
        'color': '#3b82f6',
        'subjects': {
            'analysis1':    {'name': 'التحليل الرياضي 1', 'name_en': 'Analysis 1',                    'icon': '∫', 'color': '#6366f1', 'domain': 'mathematics'},
            'algebra1':     {'name': 'الجبر 1',           'name_en': 'Algebra 1',                     'icon': 'χ', 'color': '#8b5cf6', 'domain': 'mathematics'},
            'chemistry1':   {'name': 'الكيمياء 1',        'name_en': 'Chemistry 1',                   'icon': '⚗', 'color': '#10b981', 'domain': 'science'},
            'physics1':     {'name': 'الفيزياء 1',        'name_en': 'Physics 1',                     'icon': '⚛', 'color': '#0ea5e9', 'domain': 'science'},
            'cs1':          {'name': 'علوم الحاسوب 1',    'name_en': 'Computer Science 1',            'icon': '</>', 'color': '#f59e0b', 'domain': 'computing'},
            'drawing':      {'name': 'الرسم التقني',      'name_en': 'Technical Drawing',             'icon': '📐', 'color': '#ec4899', 'domain': 'engineering'},
            'probstat':     {'name': 'الاحتمالات والإحصاء','name_en': 'Probability and Statistics',  'icon': '∑', 'color': '#ef4444', 'domain': 'mathematics'},
            'humaneng1':    {'name': 'الهندسة البشرية 1', 'name_en': 'Human Engineering 1',           'icon': '🧠', 'color': '#14b8a6', 'domain': 'engineering'},
            'economics1':   {'name': 'مدخل إلى الاقتصاد', 'name_en': 'Introduction to Economics',    'icon': '📊', 'color': '#f97316', 'domain': 'social'},
            'english1':     {'name': 'اللغة الإنجليزية 1','name_en': 'English 1',                    'icon': '🇬🇧', 'color': '#06b6d4', 'domain': 'language'},
            'french1':      {'name': 'اللغة الفرنسية 1',  'name_en': 'French 1',                     'icon': '🇫🇷', 'color': '#a855f7', 'domain': 'language'},
        }
    },
    'S2': {
        'name': 'الفصل الثاني',
        'name_en': 'Semester 2',
        'color': '#10b981',
        'subjects': {
            'analysis2':    {'name': 'التحليل الرياضي 2', 'name_en': 'Analysis 2',                    'icon': '∬', 'color': '#6366f1', 'domain': 'mathematics'},
            'algebra2':     {'name': 'الجبر 2',           'name_en': 'Algebra 2',                     'icon': 'Ω', 'color': '#8b5cf6', 'domain': 'mathematics'},
            'chemistry2':   {'name': 'الكيمياء 2',        'name_en': 'Chemistry 2',                   'icon': '🧪', 'color': '#10b981', 'domain': 'science'},
            'physics2':     {'name': 'الفيزياء 2',        'name_en': 'Physics 2',                     'icon': '🔬', 'color': '#0ea5e9', 'domain': 'science'},
            'cs2':          {'name': 'علوم الحاسوب 2',    'name_en': 'Computer Science 2',            'icon': '💻', 'color': '#f59e0b', 'domain': 'computing'},
            'cad':          {'name': 'التصميم بمساعدة الحاسوب', 'name_en': 'Computer-Aided Design',  'icon': '🖥', 'color': '#ec4899', 'domain': 'engineering'},
            'probability':  {'name': 'الاحتمالات',        'name_en': 'Probability',                   'icon': 'P(x)', 'color': '#ef4444', 'domain': 'mathematics'},
            'humaneng2':    {'name': 'الهندسة البشرية 2', 'name_en': 'Human Engineering 2',           'icon': '⚙', 'color': '#14b8a6', 'domain': 'engineering'},
            'economics2':   {'name': 'اقتصاد المؤسسات',  'name_en': 'Economics of Enterprises',      'icon': '🏢', 'color': '#f97316', 'domain': 'social'},
            'english2':     {'name': 'اللغة الإنجليزية 2','name_en': 'English 2',                    'icon': '🇬🇧', 'color': '#06b6d4', 'domain': 'language'},
            'french2':      {'name': 'اللغة الفرنسية 2',  'name_en': 'French 2',                     'icon': '🇫🇷', 'color': '#a855f7', 'domain': 'language'},
        }
    }
}

# Flat subjects map for easy lookup
ALL_SUBJECTS = {}
for sem_id, sem in SEMESTERS.items():
    for subj_id, subj in sem['subjects'].items():
        ALL_SUBJECTS[subj_id] = {**subj, 'semester': sem_id}

ai_assistant = AIAssistant()

# Create upload dirs
os.makedirs('uploads', exist_ok=True)
os.makedirs('data', exist_ok=True)
for subj_id in ALL_SUBJECTS:
    os.makedirs(f'uploads/{subj_id}', exist_ok=True)


@app.route('/')
def index():
    semesters_data = {}
    for sem_id, sem in SEMESTERS.items():
        subjects_with_files = {}
        for subj_id, subj in sem['subjects'].items():
            folder = f'uploads/{subj_id}'
            files = [f for f in os.listdir(folder) if f.endswith('.pdf')] if os.path.exists(folder) else []
            subjects_with_files[subj_id] = {**subj, 'file_count': len(files)}
        semesters_data[sem_id] = {**sem, 'subjects': subjects_with_files}
    return render_template('index.html', semesters=semesters_data)


@app.route('/subject/<subject_id>')
def subject(subject_id):
    if subject_id not in ALL_SUBJECTS:
        return "Subject not found", 404
    subject_info = ALL_SUBJECTS[subject_id]
    folder = f'uploads/{subject_id}'
    files = [f for f in os.listdir(folder) if f.endswith('.pdf')] if os.path.exists(folder) else []
    sem_id = subject_info['semester']
    semester_info = SEMESTERS[sem_id]
    return render_template('subject.html',
                           subject_id=subject_id,
                           subject=subject_info,
                           files=files,
                           semester=semester_info,
                           sem_id=sem_id)


@app.route('/upload')
def upload_page():
    return render_template('upload.html', semesters=SEMESTERS, all_subjects=ALL_SUBJECTS)


@app.route('/api/upload', methods=['POST'])
def upload_file():
    try:
        subject_id = request.form.get('subject')
        if not subject_id or subject_id not in ALL_SUBJECTS:
            return jsonify({'error': 'يرجى اختيار مادة صحيحة'}), 400
        if 'files' not in request.files:
            return jsonify({'error': 'لم يتم اختيار أي ملف'}), 400

        files = request.files.getlist('files')
        uploaded, errors = [], []

        # التأكد من وجود مجلد المادة
        subject_folder = os.path.join('uploads', subject_id)
        os.makedirs(subject_folder, exist_ok=True)

        for file in files:
            if not file.filename:
                continue
            if not file.filename.lower().endswith('.pdf'):
                errors.append(f'{file.filename}: يجب أن يكون PDF')
                continue
            filename = secure_filename(file.filename)
            filepath = os.path.join(subject_folder, filename)
            file.save(filepath)
            
            # التحقق من أن الملف تم حفظه بنجاح
            if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
                uploaded.append(filename)
            else:
                errors.append(f'{file.filename}: فشل في حفظ الملف')
                continue

        if uploaded:
            # حذف جميع ملفات الكاش المرتبطة بهذه المادة
            cache_file = f'data/{subject_id}_text.json'
            if os.path.exists(cache_file):
                try:
                    os.remove(cache_file)
                except:
                    pass
            
            # إبطال الكاش في الذاكرة
            ai_assistant.invalidate_cache(subject_id)
            
            # إعادة استخراج النص فوراً للتأكد من أنه يعمل
            try:
                extracted_text = ai_assistant.extract_pdf_text(subject_id, force_reload=True)
                print(f"[DEBUG] تم استخراج {len(extracted_text)} حرف من ملفات {subject_id}")
            except Exception as e:
                print(f"[DEBUG] خطأ في استخراج النص: {e}")
            
            return jsonify({'success': True, 'uploaded': uploaded, 'errors': errors})
        return jsonify({'error': 'فشل رفع الملفات', 'errors': errors}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        message = data.get('message', '').strip()
        subject_id = data.get('subject_id', '')
        history = data.get('history', [])
        mode = data.get('mode', 'chat')  # chat | explain | exercise | summary

        if not message:
            return jsonify({'error': 'الرسالة فارغة'}), 400
        if subject_id not in ALL_SUBJECTS:
            return jsonify({'error': 'المادة غير موجودة'}), 400

        subject_info = ALL_SUBJECTS[subject_id]
        response = ai_assistant.chat(message, subject_id, subject_info, history, mode)
        return jsonify({'response': response})
    except Exception as e:
        return jsonify({'error': 'حدث خطأ في المساعد الذكي. يرجى المحاولة لاحقاً.'}), 500


@app.route('/api/files/<subject_id>')
def get_files(subject_id):
    if subject_id not in ALL_SUBJECTS:
        return jsonify({'error': 'Not found'}), 404
    folder = f'uploads/{subject_id}'
    files = [f for f in os.listdir(folder) if f.endswith('.pdf')] if os.path.exists(folder) else []
    return jsonify({'files': files})


@app.route('/api/delete-file', methods=['POST'])
def delete_file():
    try:
        data = request.json
        subject_id = data.get('subject_id')
        filename = data.get('filename')
        if subject_id not in ALL_SUBJECTS:
            return jsonify({'error': 'Not found'}), 404
        filepath = os.path.join('uploads', subject_id, secure_filename(filename))
        if os.path.exists(filepath):
            os.remove(filepath)
            for cache_f in [f'data/{subject_id}_text.json', f'data/{subject_id}_chunks.json']:
                if os.path.exists(cache_f):
                    os.remove(cache_f)
            ai_assistant.invalidate_cache(subject_id)
            return jsonify({'success': True})
        return jsonify({'error': 'File not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/summary/<subject_id>', methods=['POST'])
def get_summary(subject_id):
    if subject_id not in ALL_SUBJECTS:
        return jsonify({'error': 'Not found'}), 404
    subject_info = ALL_SUBJECTS[subject_id]
    response = ai_assistant.generate_summary(subject_id, subject_info)
    return jsonify({'response': response})


@app.route('/api/exercises/<subject_id>', methods=['POST'])
def get_exercises(subject_id):
    if subject_id not in ALL_SUBJECTS:
        return jsonify({'error': 'Not found'}), 404
    data = request.json or {}
    topic = data.get('topic', '')
    subject_info = ALL_SUBJECTS[subject_id]
    response = ai_assistant.generate_exercises(subject_id, subject_info, topic)
    return jsonify({'response': response})


@app.route('/pdf/<subject_id>/<filename>')
def serve_pdf(subject_id, filename):
    return send_from_directory(os.path.join('uploads', subject_id), filename, mimetype='application/pdf')


@app.route('/api/subjects')
def get_subjects():
    return jsonify(ALL_SUBJECTS)


@app.route('/api/semesters')
def get_semesters():
    return jsonify(SEMESTERS)


if __name__ == '__main__':
    # تم تعديل هذا الجزء فقط ليدعم النشر على Render مع الحفاظ على debug=True كما تريد
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=True, host='0.0.0.0', port=port)
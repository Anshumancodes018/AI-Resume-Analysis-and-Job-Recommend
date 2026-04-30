from flask import Flask, render_template, request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from database import db, User, Application, ResumeHistory, JobAlert
from ai_model import analyze_resume
from flask_mail import Mail, Message
from chatbot import ResumeChatbot
import os
import tempfile
import shutil
import time
import json
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('FLASK_SECRET_KEY', 'fallback-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Email configuration
app.config['MAIL_SERVER'] = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
app.config['MAIL_PORT'] = int(os.getenv('MAIL_PORT', 587))
app.config['MAIL_USE_TLS'] = os.getenv('MAIL_USE_TLS', 'true').lower() == 'true'
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')
app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_DEFAULT_SENDER')

mail = Mail(app)
db.init_app(app)

# Initialize chatbot
chatbot = ResumeChatbot()

ALLOWED_EXTENSIONS = {'pdf', 'docx', 'txt'}

with app.app_context():
    db.create_all()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    return render_template('index.html')

# ===== AUTHENTICATION =====
@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    name = data.get('name')
    email = data.get('email')
    phone = data.get('phone')
    password = data.get('password')

    if not all([name, email, phone, password]):
        return jsonify({'success': False, 'message': 'All fields are required'}), 400

    existing_user = User.query.filter((User.email == email) | (User.phone == phone)).first()
    if existing_user:
        return jsonify({'success': False, 'message': 'Email or phone already registered'}), 400

    hashed_password = generate_password_hash(password)
    new_user = User(name=name, email=email, phone=phone, password=hashed_password)
    db.session.add(new_user)
    db.session.commit()

    session['user_id'] = new_user.id
    session['user_name'] = new_user.name

    return jsonify({
        'success': True,
        'message': 'Registration successful',
        'user': {'name': new_user.name, 'email': new_user.email, 'phone': new_user.phone}
    })

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    email_phone = data.get('emailPhone')
    password = data.get('password')

    if not email_phone or not password:
        return jsonify({'success': False, 'message': 'All fields are required'}), 400

    user = User.query.filter((User.email == email_phone) | (User.phone == email_phone)).first()
    if not user or not check_password_hash(user.password, password):
        return jsonify({'success': False, 'message': 'Invalid email/phone or password'}), 401

    session['user_id'] = user.id
    session['user_name'] = user.name

    return jsonify({
        'success': True,
        'message': 'Login successful',
        'user': {'name': user.name, 'email': user.email, 'phone': user.phone}
    })

@app.route('/api/forgot', methods=['POST'])
def forgot():
    data = request.json
    email_phone = data.get('emailPhone')
    new_password = data.get('newPassword')

    if not email_phone or not new_password:
        return jsonify({'success': False, 'message': 'All fields are required'}), 400

    user = User.query.filter((User.email == email_phone) | (User.phone == email_phone)).first()
    if not user:
        return jsonify({'success': False, 'message': 'Email/Phone not found'}), 404

    user.password = generate_password_hash(new_password)
    db.session.commit()

    return jsonify({'success': True, 'message': 'Password reset successful'})

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True, 'message': 'Logged out'})

@app.route('/api/current_user', methods=['GET'])
def current_user():
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        if user:
            return jsonify({
                'loggedIn': True,
                'user': {'name': user.name, 'email': user.email, 'phone': user.phone}
            })
    return jsonify({'loggedIn': False})

# ===== RESUME ANALYSIS =====
@app.route('/api/analyze', methods=['POST'])
def analyze():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Please login first'}), 401

    file = request.files.get('resume')
    if not file:
        return jsonify({'success': False, 'message': 'No file uploaded'}), 400

    if not allowed_file(file.filename):
        return jsonify({'success': False, 'message': 'File type not allowed. Please upload PDF, DOCX, or TXT'}), 400

    file_ext = file.filename.rsplit('.', 1)[1].lower()
    # Save temporary file
    with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{file_ext}') as tmp:
        file.save(tmp.name)
        temp_path = tmp.name

    try:
        result, error = analyze_resume(temp_path, file_ext)
        if error:
            os.remove(temp_path)
            return jsonify({'success': False, 'message': error}), 400

        # Save permanent copy
        timestamp = int(time.time())
        permanent_filename = f"{session['user_id']}_{timestamp}.{file_ext}"
        permanent_path = os.path.join(app.config['UPLOAD_FOLDER'], permanent_filename)
        shutil.copy(temp_path, permanent_path)
        os.remove(temp_path)

        # Save to resume history
        history = ResumeHistory(
            user_id=session['user_id'],
            resume_file_path=permanent_path,
            analysis_result=json.dumps(result),
            ats_score=result['ats_score'],
            skills=json.dumps(result.get('skills_found', [])),
            is_active=True
        )
        # Deactivate previous active resume
        old_active = ResumeHistory.query.filter_by(user_id=session['user_id'], is_active=True).first()
        if old_active:
            old_active.is_active = False
        db.session.add(history)
        db.session.commit()

        response = {
            'success': True,
            'atsScore': result['ats_score'],
            'tips': result['tips'],
            'jobs': result['jobs'],
            'skills': result['skills_found']
        }
        return jsonify(response)

    except Exception as e:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        return jsonify({'success': False, 'message': f'Analysis error: {str(e)}'}), 500

# ===== RESUME HISTORY =====
@app.route('/api/resume_history', methods=['GET'])
def get_resume_history():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Login required'}), 401

    histories = ResumeHistory.query.filter_by(user_id=session['user_id']).order_by(ResumeHistory.uploaded_at.desc()).all()
    history_list = []
    for h in histories:
        history_list.append({
            'id': h.id,
            'uploaded_at': h.uploaded_at.strftime('%Y-%m-%d %H:%M'),
            'ats_score': h.ats_score,
            'skills': json.loads(h.skills) if h.skills else [],
            'is_active': h.is_active
        })
    return jsonify({'success': True, 'history': history_list})

# ===== APPLICATION TRACKING =====
@app.route('/api/save_application', methods=['POST'])
def save_application():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Login required'}), 401

    data = request.json
    job = data.get('job')
    if not job:
        return jsonify({'success': False, 'message': 'Job data missing'}), 400

    app_entry = Application(
        user_id=session['user_id'],
        job_title=job.get('title'),
        company=job.get('company'),
        location=job.get('location'),
        salary=job.get('salary'),
        apply_link=job.get('link'),
        status='applied'
    )
    db.session.add(app_entry)
    db.session.commit()

    return jsonify({'success': True, 'message': 'Application saved'})

@app.route('/api/applications', methods=['GET'])
def get_applications():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Login required'}), 401

    apps = Application.query.filter_by(user_id=session['user_id']).order_by(Application.applied_date.desc()).all()
    app_list = []
    for a in apps:
        app_list.append({
            'id': a.id,
            'job_title': a.job_title,
            'company': a.company,
            'location': a.location,
            'salary': a.salary,
            'apply_link': a.apply_link,
            'applied_date': a.applied_date.strftime('%Y-%m-%d'),
            'status': a.status,
            'notes': a.notes,
            'next_followup': a.next_followup.strftime('%Y-%m-%d') if a.next_followup else None
        })
    return jsonify({'success': True, 'applications': app_list})

# ===== EMAIL ALERTS =====
@app.route('/api/send_job_alert', methods=['POST'])
def send_job_alert():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Login required'}), 401

    data = request.json
    jobs = data.get('jobs', [])
    email = data.get('email')

    if not jobs or not email:
        return jsonify({'success': False, 'message': 'No jobs or email provided'}), 400

    html_body = "<h3>Your Personalized Job Matches from ResumeAI Pro</h3><ul>"
    for job in jobs:
        html_body += f"<li><a href='{job['link']}'>{job['title']} at {job['company']}</a> - {job['location']} - {job['salary']}</li>"
    html_body += "</ul><p>Good luck with your job search!</p>"

    msg = Message(
        subject="Your Job Matches from ResumeAI Pro",
        recipients=[email],
        html=html_body
    )

    try:
        mail.send(msg)
        return jsonify({'success': True, 'message': 'Email sent successfully'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ===== CHATBOT =====
@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    message = data.get('message', '')
    user_name = None
    if 'user_id' in session:
        user = User.query.get(session['user_id'])
        if user:
            user_name = user.name.split()[0]  # first name
    response = chatbot.get_response(message, user_name)
    return jsonify({'response': response})

if __name__ == '__main__':
    app.run(debug=True)
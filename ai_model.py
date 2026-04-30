import re
import spacy
import PyPDF2
import docx
import requests
import os
import random
import json
from dotenv import load_dotenv
import nltk
from nltk.corpus import stopwords
import string

load_dotenv()

nltk.download('stopwords')
nltk.download('punkt')

nlp = spacy.load("en_core_web_sm")

ADZUNA_APP_ID = os.getenv('ADZUNA_APP_ID')
ADZUNA_APP_KEY = os.getenv('ADZUNA_APP_KEY')
ADZUNA_BASE_URL = "https://api.adzuna.com/v1/api/jobs/in/search/1"

SKILLS_DB = [
    'python', 'java', 'javascript', 'react', 'angular', 'vue', 'node.js',
    'django', 'flask', 'spring', 'sql', 'mysql', 'postgresql', 'mongodb',
    'aws', 'azure', 'gcp', 'docker', 'kubernetes', 'jenkins', 'git',
    'machine learning', 'deep learning', 'nlp', 'computer vision', 'tensorflow',
    'pytorch', 'keras', 'pandas', 'numpy', 'scikit-learn', 'tableau', 'power bi',
    'excel', 'communication', 'teamwork', 'leadership', 'project management',
    'agile', 'scrum', 'c++', 'c#', 'ruby', 'php', 'swift', 'kotlin',
    'html', 'css', 'bootstrap', 'tailwind', 'sass', 'less',
    'photoshop', 'illustrator', 'figma', 'sketch', 'adobe xd',
    'seo', 'sem', 'google analytics', 'content writing', 'copywriting'
]

def extract_text_from_pdf(file_path):
    text = ""
    try:
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                text += page.extract_text()
    except Exception as e:
        print(f"Error extracting PDF: {e}")
    return text

def extract_text_from_docx(file_path):
    text = ""
    try:
        doc = docx.Document(file_path)
        for para in doc.paragraphs:
            text += para.text + "\n"
    except Exception as e:
        print(f"Error extracting DOCX: {e}")
    return text

def extract_text_from_txt(file_path):
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            return file.read()
    except:
        try:
            with open(file_path, 'r', encoding='latin-1') as file:
                return file.read()
        except:
            return ""

def extract_skills(text):
    text = text.lower()
    text = text.translate(str.maketrans('', '', string.punctuation))
    found_skills = []
    for skill in SKILLS_DB:
        pattern = r'\b' + re.escape(skill.lower()) + r'\b'
        if re.search(pattern, text):
            found_skills.append(skill)
    doc = nlp(text)
    entities = [ent.text.lower() for ent in doc.ents if ent.label_ in ['ORG', 'PRODUCT', 'GPE']]
    return list(set(found_skills)), list(set(entities))

def calculate_ats_score(skills_found, total_skills=30):
    score = min(95, int((len(skills_found) / total_skills) * 100))
    return max(40, score)

def generate_tips(skills_found, missing_skills, ats_score):
    tips = []
    if len(skills_found) < 10:
        tips.append({'type': 'cross', 'text': 'Add more technical skills relevant to your target role'})
    else:
        tips.append({'type': 'check', 'text': f'Found {len(skills_found)} relevant skills'})
    important_skills = ['python', 'java', 'sql', 'javascript', 'communication', 'teamwork']
    missing_important = [s for s in important_skills if s in missing_skills]
    if missing_important:
        tips.append({'type': 'cross', 'text': f'Missing key skills: {", ".join(missing_important[:3])}'})
    if ats_score < 60:
        tips.append({'type': 'cross', 'text': 'Use a clean, ATS-friendly format (no tables/columns)'})
    elif ats_score < 80:
        tips.append({'type': 'check', 'text': 'Good format, but quantify your achievements with numbers'})
    else:
        tips.append({'type': 'check', 'text': 'Excellent format and keyword optimization'})
    generic_tips = [
        {'type': 'check', 'text': 'Add a professional summary at the top'},
        {'type': 'check', 'text': 'Include links to LinkedIn and GitHub'},
        {'type': 'cross', 'text': 'Remove outdated skills like MS Office if you have advanced skills'},
        {'type': 'check', 'text': 'Highlight certifications and courses'}
    ]
    tips.extend(random.sample(generic_tips, min(3, len(generic_tips))))
    return tips

def fetch_jobs_from_api(skills):
    if not ADZUNA_APP_ID or not ADZUNA_APP_KEY:
        print("Adzuna API credentials not set. Using fallback jobs.")
        return None
    query = " ".join(skills[:3]) if skills else "software developer"
    params = {
        'app_id': ADZUNA_APP_ID,
        'app_key': ADZUNA_APP_KEY,
        'results_per_page': 10,
        'what': query,
        'content-type': 'application/json'
    }
    try:
        response = requests.get(ADZUNA_BASE_URL, params=params)
        if response.status_code == 200:
            data = response.json()
            jobs = []
            for result in data.get('results', [])[:4]:
                job = {
                    'title': result.get('title', 'Unknown'),
                    'company': result.get('company', {}).get('display_name', 'Unknown'),
                    'location': result.get('location', {}).get('display_name', 'Remote'),
                    'salary': result.get('salary_min', 'Not specified'),
                    'description': result.get('description', ''),
                    'link': result.get('redirect_url', '#')
                }
                if job['salary'] != 'Not specified':
                    job['salary'] = f"${int(job['salary']):,}"
                jobs.append(job)
            return jobs
        else:
            return None
    except Exception as e:
        print(f"Error fetching jobs from API: {e}")
        return None

def get_job_recommendations(skills):
    api_jobs = fetch_jobs_from_api(skills)
    if api_jobs:
        for job in api_jobs:
            job['match'] = random.randint(70, 95)
        return api_jobs
    job_database = [
        {'title': 'Senior Data Scientist', 'company': 'Google', 'location': 'Remote', 'salary': '$150k-200k', 'skills': ['python', 'machine learning', 'sql', 'tensorflow', 'pytorch'], 'link': 'https://www.linkedin.com/jobs/view/senior-data-scientist-google'},
        {'title': 'AI/ML Engineer', 'company': 'Microsoft', 'location': 'Hybrid', 'salary': '$140k-190k', 'skills': ['python', 'deep learning', 'nlp', 'tensorflow', 'aws'], 'link': 'https://www.linkedin.com/jobs/view/ai-ml-engineer-microsoft'},
        {'title': 'Machine Learning Specialist', 'company': 'Amazon', 'location': 'On-site', 'salary': '$145k-195k', 'skills': ['python', 'machine learning', 'sql', 'aws', 'docker'], 'link': 'https://www.linkedin.com/jobs/view/ml-specialist-amazon'},
        {'title': 'Data Analyst', 'company': 'Flipkart', 'location': 'Remote', 'salary': '$60k-80k', 'skills': ['sql', 'excel', 'tableau', 'python', 'pandas'], 'link': 'https://www.linkedin.com/jobs/view/data-analyst-flipkart'},
    ]
    scored_jobs = []
    for job in job_database:
        job_skills = job['skills']
        matched_skills = set(skills) & set(job_skills)
        match_percentage = int((len(matched_skills) / len(job_skills)) * 100)
        scored_jobs.append({
            'title': job['title'],
            'company': job['company'],
            'location': job['location'],
            'salary': job['salary'],
            'match': match_percentage,
            'link': job['link']
        })
    scored_jobs.sort(key=lambda x: x['match'], reverse=True)
    return scored_jobs[:4]

def analyze_resume(file_path, file_extension):
    if file_extension == 'pdf':
        text = extract_text_from_pdf(file_path)
    elif file_extension == 'docx':
        text = extract_text_from_docx(file_path)
    elif file_extension == 'txt':
        text = extract_text_from_txt(file_path)
    else:
        return None, "Unsupported file format"
    if not text.strip():
        return None, "Could not extract text from file"
    skills_found, entities = extract_skills(text)
    ats_score = calculate_ats_score(skills_found)
    missing_skills = [s for s in SKILLS_DB if s not in skills_found]
    tips = generate_tips(skills_found, missing_skills, ats_score)
    job_recommendations = get_job_recommendations(skills_found)
    return {
        'ats_score': ats_score,
        'skills_found': skills_found[:10],
        'entities': entities[:5],
        'tips': tips,
        'jobs': job_recommendations
    }, None
# chatbot.py
import random
import re

class ResumeChatbot:
    def __init__(self):
        self.context = {}
    
    def get_response(self, message, user_name=None):
        message = message.lower().strip()
        
        # Greetings
        if re.search(r'\b(hi|hello|hey|namaste)\b', message):
            if user_name:
                return f"Hello {user_name}! How can I help you with your resume today?"
            else:
                return "Hello! I'm your AI assistant. Ask me anything about resumes, ATS scores, or jobs."
        
        # ATS score related
        if re.search(r'\b(ats|score|how.*score)\b', message):
            return "ATS (Applicant Tracking System) score is a measure of how well your resume matches a job description. Upload your resume and I'll analyze it for you!"
        
        # Resume tips
        if re.search(r'\b(tips|improve|better|suggestions)\b', message) and re.search(r'\b(resume|cv)\b', message):
            return "Here are some quick tips:\n1. Use keywords from the job description\n2. Quantify achievements (e.g., 'increased sales by 20%')\n3. Keep it to 1-2 pages\n4. Use a clean, ATS-friendly format\n5. Include relevant skills and certifications"
        
        # Job search
        if re.search(r'\b(job|find job|job search|vacancy)\b', message):
            return "You can find matching jobs after uploading your resume. Our AI matches your skills with real job postings from top companies."
        
        # Resume upload
        if re.search(r'\b(upload|how to upload)\b', message):
            return "To upload your resume, go to the Dashboard and drag & drop your file or click 'Choose File'. Supported formats: PDF, DOCX, TXT."
        
        # Thanks
        if re.search(r'\b(thanks|thank you|thankyou)\b', message):
            return "You're welcome! Feel free to ask if you need more help."
        
        # Bye
        if re.search(r'\b(bye|goodbye|see you)\b', message):
            return "Goodbye! Best of luck with your job search. Come back anytime!"
        
        # Default
        responses = [
            "I'm not sure I understand. Could you rephrase?",
            "I can help with resume tips, ATS scores, job search, and more. What do you need?",
            "Try asking about 'ATS score', 'resume tips', or 'how to upload'.",
            "I'm here to assist with your resume journey. What would you like to know?"
        ]
        return random.choice(responses)
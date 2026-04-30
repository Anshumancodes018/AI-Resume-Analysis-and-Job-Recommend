import os
from dotenv import load_dotenv

load_dotenv()
print("App ID:", os.getenv('ADZUNA_APP_ID'))
print("App Key:", os.getenv('ADZUNA_APP_KEY'))
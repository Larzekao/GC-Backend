import os
from pathlib import Path

from dotenv import load_dotenv
from django.core.asgi import get_asgi_application

BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment-specific .env file
environment = os.environ.get('ENVIRONMENT', 'development')
env_file = BASE_DIR / f'.env.{environment}' if environment != 'development' else BASE_DIR / '.env'

# Load .env file if it exists
if env_file.exists():
    load_dotenv(env_file)
else:
    # Fallback to default .env
    load_dotenv(BASE_DIR / '.env')

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'condominium.settings')

application = get_asgi_application()
#!/usr/bin/env python
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

# Load environment-specific .env file
environment = os.environ.get('ENVIRONMENT', 'development')
env_file = BASE_DIR / f'.env.{environment}' if environment != 'development' else BASE_DIR / '.env'

# Load .env file if it exists
if env_file.exists():
    load_dotenv(env_file)
else:
    # Fallback to default .env
    load_dotenv(BASE_DIR / '.env')


def main():
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'condominium.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and available on your PYTHONPATH environment variable?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
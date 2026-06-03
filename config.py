import os
import warnings
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

_WEAK_KEYS = {'fintrack-secret-2026', 'troque-por-uma-chave-secreta', 'secret', ''}

class Config:
    _raw_key = os.environ.get('SECRET_KEY', '')
    if _raw_key in _WEAK_KEYS:
        warnings.warn(
            "⚠️  SECRET_KEY não configurada ou usa valor padrão inseguro. "
            "Defina uma chave aleatória forte no arquivo .env antes de ir para produção.",
            stacklevel=2,
        )
    SECRET_KEY = _raw_key or 'fintrack-dev-only-not-for-production'

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        'sqlite:///' + os.path.join(BASE_DIR, 'fintrack.db')
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    GROQ_API_KEY = os.environ.get('GROQ_API_KEY', '')

    # Origens permitidas para CORS (separadas por vírgula no .env)
    # Ex: CORS_ORIGINS=http://localhost:5000,https://meusite.com
    CORS_ORIGINS = [
        o.strip()
        for o in os.environ.get('CORS_ORIGINS', 'http://localhost:5000').split(',')
        if o.strip()
    ]
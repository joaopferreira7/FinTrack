"""
Configuração do Gunicorn (produção). Tudo ajustável por variável de ambiente.

Workers gthread em vez de sync: a chamada à API do Groq bloqueia por até
GROQ_TIMEOUT (30s). Com workers sync, 4 análises de IA simultâneas
paravam o site inteiro; com threads, cada worker segue atendendo as
outras requisições enquanto uma espera a IA.
"""
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"

workers = int(os.environ.get("GUNICORN_WORKERS") or 2)
worker_class = "gthread"
threads = int(os.environ.get("GUNICORN_THREADS") or 4)

# Acima do GROQ_TIMEOUT (30s), com folga — antes era 120s, o que deixava
# um worker travado preso por 2 minutos.
timeout = int(os.environ.get("GUNICORN_TIMEOUT") or 60)
graceful_timeout = 30
keepalive = 5

# Recicla workers periodicamente: limita o efeito de qualquer vazamento
# de memória. O jitter evita que todos reiniciem ao mesmo tempo.
max_requests = 1000
max_requests_jitter = 100

accesslog = "-"
errorlog = "-"
loglevel = os.environ.get("GUNICORN_LOG_LEVEL", "info")

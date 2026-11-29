# ── Stage 1: dependências ─────────────────────────────────────────────────────
FROM python:3.12-slim AS deps

WORKDIR /app

# Instala dependências do sistema necessárias para psycopg2 e bcrypt
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt


# ── Stage 2: imagem final ──────────────────────────────────────────────────────
FROM python:3.12-slim AS final

WORKDIR /app

# Copia apenas as dependências já instaladas
COPY --from=deps /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=deps /usr/local/bin /usr/local/bin

# Copia o código da aplicação
COPY . .

# Usuário não-root por segurança — nunca rode como root em produção
RUN adduser --disabled-password --gecos "" --uid 1001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Health check — bate no endpoint que consulta o banco, não em "/" (que só
# renderiza o SPA e responde 200 mesmo com o Postgres fora do ar).
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health/')"

# Gunicorn em produção — NÃO o servidor de desenvolvimento Flask
# "flask db upgrade" roda antes de subir o servidor: o schema é criado/atualizado
# exclusivamente via migrations, nunca via db.create_all().
ENV FLASK_APP=run.py
CMD ["sh", "-c", "flask db upgrade && exec gunicorn \
     --workers 4 \
     --bind 0.0.0.0:8000 \
     --worker-class sync \
     --timeout 120 \
     --access-logfile - \
     --error-logfile - \
     --log-level info \
     run:app"]

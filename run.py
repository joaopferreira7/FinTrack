"""
Ponto de entrada da aplicação.

Desenvolvimento : python run.py
Produção        : gunicorn -c gunicorn.conf.py run:app
"""
import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("FLASK_HOST", "0.0.0.0"),
        port=int(os.environ.get("FLASK_PORT", 5000)),
        # debug é controlado via DevelopmentConfig.DEBUG — não hardcoded aqui
    )

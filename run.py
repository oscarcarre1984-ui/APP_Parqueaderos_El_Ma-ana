"""Punto de entrada.

Desarrollo:   flask --app run run            (escucha solo en 127.0.0.1)
Producción:   gunicorn -b 127.0.0.1:8000 'run:app'   detrás de un proxy TLS (ver README)
"""
from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)

"""Giriş noktası: `python app.py`, `flask ...` ve `gunicorn app:app`."""
import os

from motas_app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=os.getenv("FLASK_DEBUG") == "1")

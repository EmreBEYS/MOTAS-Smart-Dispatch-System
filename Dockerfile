FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /uygulama

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Uygulama root olarak çalışmaz; yalnızca yükleme klasörüne yazabilir
RUN useradd --system --uid 10001 motas && chown -R motas static/image/duyurular
USER motas

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/saglik', timeout=4)"]

CMD ["sh", "-c", "flask --app app db upgrade && exec gunicorn app:app --bind 0.0.0.0:8000 --workers ${WEB_WORKERS:-2} --threads 4 --access-logfile -"]

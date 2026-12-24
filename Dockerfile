FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt pip install --no-cache-dir -r requirements.txt
COPY --chown=10001 manage.py .
COPY --chown=10001 clinos clinos
USER 10001
CMD ["gunicorn","--no-control-socket","--bind=0.0.0.0:8000","clinos.wsgi:application"]

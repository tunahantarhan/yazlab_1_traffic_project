FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PROJECT_ROOT=/app

COPY services/decision_service/requirements.txt services/decision_service/requirements.txt
RUN pip install --no-cache-dir -r services/decision_service/requirements.txt

COPY services/decision_service services/decision_service

ENTRYPOINT ["python", "services/decision_service/main.py"]

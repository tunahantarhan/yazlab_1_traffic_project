FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PROJECT_ROOT=/app

# pip ile gelen sumo binary'si bu sistem kütüphanelerine ihtiyaç duyar
RUN apt-get update \
    && apt-get install -y --no-install-recommends libx11-6 libxext6 libxrender1 libgl1 libatomic1 libexpat1 \
    && rm -rf /var/lib/apt/lists/*

# bağımlılıklar ayrı katmanda kurulur, kod değişince tekrar indirilmez
COPY services/sumo_bridge/requirements.txt services/sumo_bridge/requirements.txt
RUN pip install --no-cache-dir -r services/sumo_bridge/requirements.txt

COPY services/sumo_bridge services/sumo_bridge

ENTRYPOINT ["python", "services/sumo_bridge/main.py"]

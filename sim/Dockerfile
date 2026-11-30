FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends libx11-6 libxext6 libxrender1 libgl1 libatomic1 libexpat1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY sim/requirements.txt sim/requirements.txt
RUN pip install --no-cache-dir -r sim/requirements.txt

COPY sim sim
RUN python sim/tools/make_routes.py

CMD ["python", "sim/runner.py"]

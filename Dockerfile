FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000 KIBOT_DATA_DIR=/var/lib/kibot OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgomp1 gosu && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10001 kibot && mkdir -p /var/lib/kibot && chown kibot:kibot /var/lib/kibot
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python setup_liveness.py && chown -R kibot:kibot /app
EXPOSE 8000
# Single process is REQUIRED while live session state and SQLite are local.
ENTRYPOINT ["sh", "/app/docker-entrypoint.sh"]

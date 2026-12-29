FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY common common
COPY workers/background-worker/ .
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001
HEALTHCHECK --interval=30s CMD python -c "import os,time; assert time.time()-os.stat('/tmp/heartbeat').st_mtime < 300"
CMD ["python","-m","app.main"]

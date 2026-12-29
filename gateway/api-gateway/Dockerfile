FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY common common
COPY gateway/api-gateway/ .
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/ready',timeout=3)"
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--backlog","4096","--timeout-keep-alive","30","--no-access-log"]

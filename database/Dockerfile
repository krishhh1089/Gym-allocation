FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY common common
COPY services services
COPY database/migrate.py .
ENV PYTHONPATH=/srv PYTHONDONTWRITEBYTECODE=1
USER 10001
CMD ["python","migrate.py"]

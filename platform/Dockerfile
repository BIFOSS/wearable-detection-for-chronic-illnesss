FROM python:3.13-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY simulate.py .
ENV NN_DB=/data/nammanaadi.db
VOLUME ["/data"]
EXPOSE 8000
# Behind HTTPS (Caddy / nginx / cloud load balancer) also set NN_SECURE_COOKIE=1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

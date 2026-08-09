FROM python:3.12-slim
WORKDIR /app
COPY common/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY common /app/common
COPY orders-svc/main.py /app/main.py
ENV SERVICE_NAME=orders-svc
ENV PORT=8003
ENV PYTHONPATH=/app
EXPOSE 8003
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port $PORT"]

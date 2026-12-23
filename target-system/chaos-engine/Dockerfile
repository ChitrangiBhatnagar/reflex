FROM python:3.12-slim
WORKDIR /app
COPY common/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY common /app/common
COPY chaos-engine/main.py /app/main.py
COPY chaos-engine/scenarios.json /app/scenarios.json
RUN pip install --no-cache-dir docker==7.1.0
ENV SERVICE_NAME=chaos-engine
ENV PORT=8100
ENV PYTHONPATH=/app
EXPOSE 8100
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port $PORT"]

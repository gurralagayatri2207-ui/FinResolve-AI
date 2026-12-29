FROM node:22-alpine AS ui
WORKDIR /ui
COPY frontend/ ./
RUN npm ci && npm run build
FROM python:3.12-slim
WORKDIR /service
COPY pyproject.toml ./
COPY app ./app
COPY data ./data
RUN pip install --no-cache-dir . && python -c 'from flashrank import Ranker; Ranker(model_name="ms-marco-TinyBERT-L-2-v2",cache_dir="/opt/flashrank",max_length=256)'
COPY --from=ui /ui/dist ./frontend/dist
RUN useradd -m agent && mkdir /storage && chown agent /storage && chmod -R a+rX /opt/flashrank
USER agent
ENV DB_PATH=/storage/complaints.sqlite3 FLASHRANK_CACHE=/opt/flashrank FLASHRANK_ENABLED=1 PORT=8000
EXPOSE 8000
CMD ["sh","-c","exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

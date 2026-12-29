FROM node:22-alpine AS ui
WORKDIR /ui
COPY frontend/ ./
RUN npm ci && npm run build
FROM python:3.12-slim
WORKDIR /service
COPY pyproject.toml ./
COPY app ./app
COPY data ./data
RUN pip install --no-cache-dir .
COPY --from=ui /ui/dist ./frontend/dist
RUN useradd -m agent && mkdir /storage && chown agent /storage
USER agent
ENV DB_PATH=/storage/complaints.sqlite3
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]

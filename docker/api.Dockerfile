FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 FASTEMBED_CACHE_PATH=/opt/models
WORKDIR /app/backend

COPY backend/requirements.txt .
RUN pip install --disable-pip-version-check -r requirements.txt
# the small language model is part of the image, so nothing downloads at start-up
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5')"

COPY backend/ /app/backend/
COPY data/description_fixes.json /app/data/
COPY frontend/public/authors/ /app/frontend/public/authors/
COPY docker/prepare.sh docker/api-start.sh /app/docker/
RUN sed -i 's/\r$//' /app/docker/*.sh

ENTRYPOINT ["sh", "/app/docker/api-start.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY backend/pyproject.toml /app/pyproject.toml
COPY backend/app /app/app
COPY backend/modelfiles /app/modelfiles

RUN pip install --no-cache-dir \
    fastapi \
    "uvicorn[standard]" \
    httpx \
    python-multipart \
    pydantic \
    pypdf \
    numpy \
    faiss-cpu \
    scipy \
    scikit-learn \
    huggingface-hub \
    Pillow \
    tqdm \
    transformers

RUN pip install --no-cache-dir \
    --index-url https://download.pytorch.org/whl/cpu \
    torch==2.7.0

RUN pip install --no-cache-dir \
    sentence-transformers==3.4.1 \
    --no-deps

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

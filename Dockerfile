FROM python:3.12-slim

RUN useradd -m -u 1000 user \
 && mkdir -p /home/user/app/data /home/user/app/chroma_db \
 && chown -R user:user /home/user/app
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    CHROMA_PERSIST_DIR=/home/user/app/chroma_db
WORKDIR /home/user/app

COPY --chown=user:user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Download the embedding model at build time, as the runtime user
RUN python -c "from chromadb.utils.embedding_functions import DefaultEmbeddingFunction as D; D()(['warmup'])"

COPY --chown=user:user src/ ./src/
COPY --chown=user:user demo_data/ ./demo_data/

EXPOSE 8000
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
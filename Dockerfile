FROM python:3.10-slim
WORKDIR /opt/research
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/opt/research OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && pip check
COPY . .
RUN mkdir -p .local && chown -R 10001:10001 .local
USER 10001
ENV HOME=/opt/research/.local
CMD ["python","-m","uvicorn","backend.main:app","--host","0.0.0.0","--port","8765","--no-access-log"]

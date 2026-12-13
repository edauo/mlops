FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /opt/beyond-numbers
COPY requirements-ml-serving.txt ./
RUN pip install --no-cache-dir -r requirements-ml-serving.txt \
    && useradd --create-home --uid 10001 appuser
COPY app/__init__.py ./app/__init__.py
COPY app/config.py ./app/config.py
COPY app/ml_contract ./app/ml_contract
COPY app/mlops ./app/mlops
RUN mkdir -p /opt/beyond-numbers/outputs/mlops/production \
    && chown -R appuser:appuser /opt/beyond-numbers
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.mlops.service:app", "--host", "0.0.0.0", "--port", "8000"]

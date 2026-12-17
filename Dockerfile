FROM python:3.14-slim
WORKDIR /opt/mei
COPY pyproject.toml ./
COPY app ./app
COPY frontend ./frontend
COPY semantic ./semantic
COPY infrastructure ./infrastructure
COPY data/mlops/observations.csv ./data/mlops/observations.csv
COPY docs/jalon_02_audit_donnees/01_INVENTAIRE_SOURCES.csv ./docs/jalon_02_audit_donnees/01_INVENTAIRE_SOURCES.csv
RUN pip install --no-cache-dir ".[assistant,pipeline]"
RUN useradd --create-home --uid 10001 mei
USER mei

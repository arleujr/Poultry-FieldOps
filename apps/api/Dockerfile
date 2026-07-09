FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=300 \
    PIP_RETRIES=10

WORKDIR /app

RUN addgroup --system fieldops && adduser --system --ingroup fieldops fieldops

COPY pyproject.toml ./
COPY src ./src
COPY alembic ./alembic
COPY alembic.ini ./
COPY start-demo.sh ./

RUN python -m pip install --no-cache-dir --prefer-binary . \
    && python -m pip check \
    && python -c "import alembic, sqlalchemy; from sqlalchemy.sql.schema import Column; print(f'Alembic {alembic.__version__} / SQLAlchemy {sqlalchemy.__version__}')"

USER fieldops
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=3)"

CMD ["poultry-fieldops-api"]

FROM apache/airflow:2.9.3-python3.11

# Quality + drift tooling and Feast client for materialization.
COPY --chown=airflow:root pyproject.toml /tmp/pyproject.toml

RUN pip install --no-cache-dir \
    "great-expectations>=0.18" \
    "soda-core>=3.3" \
    "soda-core-postgres>=3.3" \
    "feast[redis,postgres]>=0.40" \
    "pendulum>=3.0"

COPY --chown=airflow:root dags /opt/airflow/dags
COPY --chown=airflow:root plugins /opt/airflow/plugins

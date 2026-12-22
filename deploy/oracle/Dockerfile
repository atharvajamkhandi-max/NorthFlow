FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 northflow && chown northflow /app
COPY --chown=northflow:northflow . .
USER northflow
RUN python -c "import sqlite3,streamlit,pandas,pyarrow; db=sqlite3.connect('file:data/market_flow.db?mode=ro&immutable=1',uri=True); assert db.execute('pragma quick_check').fetchone()[0]=='ok'; assert db.execute('select max(date) from daily_prices').fetchone()[0]"
EXPOSE 8501
HEALTHCHECK --interval=10s --timeout=4s --start-period=30s --retries=5 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health',timeout=3)"
CMD ["python","-m","streamlit","run","app.py","--server.address=0.0.0.0","--server.port=8501","--server.fileWatcherType=none","--server.runOnSave=false"]

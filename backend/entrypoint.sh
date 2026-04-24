#!/bin/bash
set -e

echo "⏳ Waiting for Postgres to be ready..."
python -c "
import time, sys
from sqlalchemy import create_engine, text
import os
url = os.environ['DATABASE_URL']
engine = create_engine(url)
for i in range(30):
    try:
        with engine.connect() as c:
            c.execute(text('SELECT 1'))
        print('✅ Postgres is ready')
        break
    except Exception:
        time.sleep(1)
else:
    print('❌ Postgres not ready after 30s')
    sys.exit(1)
"

echo "🗄️ Creating pgvector extension..."
python -c "
from sqlalchemy import create_engine, text
import os
engine = create_engine(os.environ['DATABASE_URL'])
with engine.connect() as c:
    c.execute(text('CREATE EXTENSION IF NOT EXISTS vector'))
    c.commit()
print('✅ pgvector extension ready')
"

echo "🌱 Seeding database..."
python -m app.seed

echo "🧠 Generating embeddings..."
python -m scripts.embed_products

echo "🚀 Starting server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000

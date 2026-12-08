#!/bin/sh
set -eu
mkdir -p /var/data
if [ ! -f /var/data/intelligence_hub.db ] && [ -f /app/data/database/intelligence_hub.db ]; then
  cp /app/data/database/intelligence_hub.db /var/data/intelligence_hub.db
fi
exec streamlit run app.py --server.address 0.0.0.0 --server.port "${PORT:-10000}" --server.headless true

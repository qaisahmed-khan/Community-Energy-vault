#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
echo 'Use npm run node in a separate terminal; this script preserves an existing verified deployment.'
.venv/bin/python -m cev.cli deploy --network local
exec .venv/bin/python -m streamlit run app/Home.py --server.address 127.0.0.1 --server.headless true

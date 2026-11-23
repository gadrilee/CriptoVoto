#!/bin/sh
# prepara el secreto de sesión y, si se pide, siembra datos de demostración antes de arrancar gunicorn
set -e

# el secreto se crea una sola vez, antes de que gunicorn lance sus workers
python -c "from evote.config import load_config; from evote.core.session_token import get_secret; get_secret(load_config())"

DATA_DIR="${EVOTE_DATA_DIR:-/app/data}"
if [ "${EVOTE_AUTOSEED:-0}" = "1" ] && [ ! -f "${EVOTE_DB:-$DATA_DIR/evote.db}" ]; then
    echo "primer arranque, sembrando datos de demostración, puede tardar un minuto"
    python scripts/seed_demo.py
fi

exec "$@"

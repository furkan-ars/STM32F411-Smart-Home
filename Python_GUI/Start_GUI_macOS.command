#!/bin/bash
set -e
cd "$(dirname "$0")"

if [ -x ".venv/bin/python" ] && ".venv/bin/python" -c "import PySide6, pyqtgraph, serial, numpy" >/dev/null 2>&1; then
  exec ".venv/bin/python" main.py "$@"
fi

PY_SYS=""
for cand in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$cand" >/dev/null 2>&1; then
    if [ -z "$PY_SYS" ]; then
      PY_SYS="$cand"
    fi
    if "$cand" -c "import PySide6, pyqtgraph, serial, numpy" >/dev/null 2>&1; then
      exec "$cand" main.py "$@"
    fi
  fi
done

if [ -z "$PY_SYS" ]; then
  echo "Python 3.10-3.13 bulunamadi. Lutfen python.org uzerinden Python 3 kurun."
  read -r -p "Kapatmak icin Enter'a basin..." _
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "Sanal ortam olusturuluyor..."
  "$PY_SYS" -m venv .venv
fi

echo "Gerekli Python paketleri kuruluyor (ilk kurulumda internet gerekir)..."
".venv/bin/python" -m pip install --disable-pip-version-check -r requirements.txt

exec ".venv/bin/python" main.py "$@"

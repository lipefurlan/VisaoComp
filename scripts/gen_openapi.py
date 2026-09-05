"""Gera `backend/openapi.json` sem subir servidor (usado pela CI e pelo `npm run gen:api`)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "backend"))

from app.main import app  # noqa: E402

destino = RAIZ / "backend" / "openapi.json"
destino.write_text(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"openapi.json gravado em {destino}")

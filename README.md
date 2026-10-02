# VisaoComp

Local web platform for industrial visual inspection with YOLO: collect images, label them, train, evaluate, and run live inspection that counts each part and raises a signal when one is non-conforming — all from the browser, without a terminal.

Built for an undergraduate capstone project (Computer Vision System) at FACAMP. It replaces **DETEKTA**, the team's earlier PyQt5 desktop app.

![Dashboard: non-conformity rate, Pareto by class and response time](site/telas/dashboard.png)

## What it does

| Screen | What it does |
|---|---|
| **Capture guide** | photo/scene/session targets shown next to the project's actual state |
| **Images** | upload and import of YOLO exports (folder or ZIP); duplicates skipped by SHA-256 |
| **Label** | bounding-box editor: drag, `1..9` to pick a class, `Delete`, arrow keys with autosave |
| **Datasets** | random or per-session split, with a preview before writing and stated limitations |
| **Training** | presets sized to the available VRAM, per-epoch progress, metrics, and the equivalent `yolo` command |
| **Models** | promote, activate and evaluate, with a flag when a metric is contaminated |
| **Playground** | test a single image against the active model |
| **Inspection** | live video, per-part counting, output signal (lamp/webhook), response time |
| **Dashboard** | non-conformity rate, Pareto by class, latency against the line's target |
| **History** | sessions with drill-down and CSV export |
| **Phone** | demo mode from a phone's browser (requires HTTPS) |

Measured on an RTX 3060 Laptop GPU (6 GB):

    "Quick" training (8 epochs, 108 images) ....  25 s
    evaluation in a subprocess .................   9 s
    inspection on 1280x720 video ............... 26.7 FPS

## Stack

- **Vision:** Ultralytics YOLO11, OpenCV, PyTorch (CUDA 12.6)
- **Backend:** FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, SQLite; training and evaluation run in subprocesses, and only the API writes to the database
- **Frontend:** React, Vite, TypeScript, Tailwind, TanStack Query, Konva (labeling canvas)
- **Auth and licensing:** JWT with three roles (admin, supervisor, operator), multi-tenant by `empresa_id`, offline-verifiable Ed25519 license keys

A single `uvicorn` process serves both the API and the React build at `http://localhost:8000`. No Docker, no cloud, no remote database: images, datasets and runs stay on the machine.

## Running locally

Requirements: Windows 11, Python 3.11 (x64), Node.js, and an NVIDIA GPU with a recent driver (CPU works for small runs).

### Backend

```powershell
cd backend
python -m venv .venv; .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-gpu.txt     # torch/torchvision cu126 (~2.5 GB)
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in the values.

> On Windows, YOLO training needs `workers=0`; without it the DataLoader spawn kills the run with "DataLoader worker exited unexpectedly".

### Frontend

```powershell
cd frontend
npm install
npm run dev     # http://localhost:5173, proxies /api to :8000
```

### Demo mode

`run_demo.ps1` builds the frontend, starts `uvicorn` without `--reload`, checks CUDA and free VRAM, and opens `http://localhost:8000`. `reset_demo.ps1` wipes the database and reloads the seed data.

## Repository rules

- Secrets live **only** in `.env` (gitignored); `.env.example` documents each variable.
- The Ed25519 private key used to sign licenses lives in `.keys/`, outside version control.
- `storage/` is never committed: images, datasets, runs and the SQLite database stay on disk.
- `docs/runs_oficiais/**/*.pt` are the only versioned weights, via Git LFS.

Planning and design decisions (in Portuguese) are in [`PLANO.md`](PLANO.md) and [`docs/decisoes.md`](docs/decisoes.md).

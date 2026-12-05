# 🏰 EcoStory Backend API

A professional, modular FastAPI backend designed for the EcoStory platform. This project follows **Senior Architect** best practices, featuring type-safe configuration, secure secret management, and a highly scalable service module system.

---

## 🚀 Key Architectural Features

- **Standardized API Interface**: Unified `msg` / `metadata` structure with `request_id` for every response.
- **Type-Safe Configuration**: Centralized settings management using **Pydantic Settings**.
- **Professional Secret Management**: Zero-secret code and scripts using **Google Cloud Secret Manager**.
- **Modular Design**: Completely decoupled modules for Services, Historical Sites, FCM, and Text Processing.
- **Dynamic Service Engine**: File-based dynamic form and service listing configuration for easy updates.

---

## 🛠 Technology Stack

- **Framework**: FastAPI (Python 3.13+)
- **Database**: Google Cloud Firestore & Pinecone (Vector Search)
- **Security**: Firebase Admin SDK & Google Secret Manager
- **AI/LLM**: OpenAI GPT Models
- **Infrastucture**: Google Cloud Run (Containerized)

---

## 📋 Local Development Setup

### 1. Prerequisites
- [uv](https://docs.astral.sh/uv/) — Python package and project manager. Install it globally (not inside a venv):
  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```
  Then open a new terminal (restart VS Code if needed) and check with `uv --version`.
- [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) (Logged in with `gcloud auth login`)
- A Firebase Service Account JSON file.

Python itself does not need to be installed separately: uv reads `.python-version` (3.13) and downloads it if missing.

### 2. Installation
```powershell
uv sync
```
This creates `.venv` and installs the exact package versions from `uv.lock`. Run it again after every `git pull`.

### 3. Local Configuration
Create a `.env` file in the root directory:
```env
DEBUG=true
DEBUG_SKIP_VERIFY=true  # Allows browser/Postman testing without heavy auth headers
GOOGLE_CLOUD_PROJECT=ecostory-b31b6
FIREBASE_SERVICE_ACCOUNT_PATH=firebase-service-account.json

# Local API Keys (for local testing only)
OPENAI_API_KEY=sk-xxxx...
PINECONE_API_KEY=pcsk_xxxx...
...

```

`ENVIRONMENT` defaults to `dev`; leave it unset locally. Deploy scripts set it to `prod` on Cloud Run, and `/api/health` reports it.

### 4. Running Locally
```powershell
uv run uvicorn src.main:app --reload
```
- **API URL**: `http://127.0.0.1:8000/api`
- **Docs (Swagger)**: `http://127.0.0.1:8000/docs`

`uv run` uses `.venv` automatically — no need to activate it. (To activate manually anyway: `.venv\Scripts\Activate.ps1`.)

---

## 📦 Managing Dependencies (uv)

Dependencies live in `pyproject.toml` (allowed versions) and `uv.lock` (exact installed versions of every package). **Always commit both files together** — the Docker build uses `uv sync --frozen` and fails if they don't match.

| Task | Command |
|---|---|
| Install / sync after `git pull` | `uv sync` |
| Add a package | `uv add httpx` |
| Add with a version limit | `uv add "openai>=3.60,<4"` |
| Add a dev-only tool (not shipped to prod) | `uv add --dev pytest` |
| Remove a package | `uv remove httpx` |
| See outdated packages | `uv tree --outdated --depth 1` |
| Upgrade one package | `uv lock --upgrade-package openai` then `uv sync` |
| Upgrade everything | `uv lock --upgrade` then `uv sync` |
| List installed packages | `uv pip list` |
| Show the dependency tree | `uv tree` |
| Check `uv.lock` matches `pyproject.toml` | `uv lock --check` |
| Run a script | `uv run python -m scripts.my_script` |
| Update uv itself | `uv self update` |

Upgrade one package at a time, test, then commit. If you update uv locally, also update the pinned version in the `Dockerfile` (`COPY --from=ghcr.io/astral-sh/uv:<version>`).

There is no `requirements.txt` anymore — don't use `pip install` in this project.

---

## ☁️ Production Deployment

### 🏛️ The "Architect" Pattern
This project uses **Google Cloud Secret Manager**. All sensitive keys are stored in the cloud, NOT in the code or deployment scripts.

### 🌍 Environments
| Environment | GCP project | Cloud Run region | Deploy script |
|---|---|---|---|
| **prod** | `ecostory-b31b6` | `asia-south2` (Delhi, next to Firestore) | `.\deploy-prod.bat` |
| **old live** (being retired) | `ecostory-site` | `us-central1` | `.\deploy.bat` |
| **dev** (planned) | `ecostory-site` | `us-central1` | `deploy-dev.bat` (not created yet) |

The backend is being moved from `ecostory-site` to `ecostory-b31b6`. Until the mobile app, Cloud Functions and admin panel point to the new prod URL, real users are still on the **old live** service — `.\deploy.bat` changes what users see immediately.

Deploy scripts upload the current folder, whichever git branch you are on, so only deploy tested code.

### 🚀 Deploying to Cloud Run
```powershell
.\deploy-prod.bat
```
*The script sets the project, region, service account and `ENVIRONMENT=prod`, and injects secrets from Secret Manager. Cloud Build builds the `Dockerfile`, which installs dependencies with `uv sync --frozen` from `uv.lock`.*

After deploying, check `/api/health` on the service URL shows the expected `environment`.

### 🔑 Updating a Secret
Run this in **Git Bash**, not PowerShell. Windows PowerShell 5.1 adds a hidden line ending (`\r\n`) to text piped into a program, which corrupts the key and breaks API calls.
```bash
printf '%s' "YOUR_NEW_OPENAI_KEY" | gcloud secrets versions add OPENAI_API_KEY --data-file=- --project=ecostory-b31b6
```
Alternatively, use the Cloud Console: **Secret Manager → secret → New Version**, and make sure there is no trailing space or newline. Redeploy (or restart) the service afterwards so it picks up the new version.

---

## 🧩 Adding New Services & Forms
The `services` module is dynamic. You can add new content without changing a single line of Python code.

1.  **Add to Service List**: Modify [src/modules/services/data/services.json](file:///c:/python_project/ecostory_backend/src/modules/services/data/services.json).
2.  **Add a Form**: Create a new JSON file in [src/modules/services/data/forms/](file:///c:/python_project/ecostory_backend/src/modules/services/data/forms/) (e.g., `new_service.json`).
3.  **Deploy**: see [Production Deployment](#️-production-deployment) for which script to use.

---

## 📂 Project Structure

```text
src/
├── config/           # Type-safe Pydantic Settings
├── core/             # Infrastructure (Auth Middleware, API Registry)
├── database/         # Firebase & Firestore Connectors
├── modules/          # Business Logic
│   ├── services/     # Dynamic Services & Form Engine [NEW]
│   ├── historical_site/
│   ├── fcm/
│   └── process_text/
└── main.py           # Entry Point & App Lifecycle
```

---

## 🔐 Security Notes
- **Production Auth**: Strictly verifies Firebase ID tokens.
- **Local Auth**: If `DEBUG_SKIP_VERIFY` is enabled, any string in the Bearer token works, but the backend still ensures the token is for the correct project.
- **Git Safety**: `.env` and `deploy.bat` (if it contains secrets) are excluded via `.gitignore`.

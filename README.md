# Voice FAQ Agent


An AI-powered voice FAQ system that allows employees to ask questions about organizational policies (HR, IT, and general company information) using voice or text input, and receive grounded answers with citations.

## Features

-  **Voice Input/Output**: Ask questions using voice and receive audio responses
-  **Document Processing**: Automatic processing of PDF, DOCX, and text documents
-  **RAG-based Search**: Retrieval-Augmented Generation for accurate, cited answers
- **Role-based Access Control**: Different permission levels for employees, HR, IT, and admins
-  **Modern Web Interface**: Responsive React frontend with intuitive design
-  **Low Latency**: Optimized for conversational voice interaction

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Frontend      │    │   Backend       │    │   AI Services   │
│   (React)       │◄──►│   (FastAPI)     │◄──►│   (Google Gemini)│
│                 │    │                 │    │                 │
│ • Voice Chat    │    │ • RAG Pipeline  │    │ • Gemini (LLM)  │
│ • Document Mgmt │    │ • Auth & RBAC   │    │ • Speech (TTS/STT)│
│ • Admin Panel   │    │ • STT/TTS       │    │ • Embeddings    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                                ▼
                       ┌─────────────────┐
                       │   Vector Store  │
                       │   (ChromaDB)    │
                       │                 │
                       │ • Document      │
                       │   Embeddings    │
                       │ • Similarity    │
                       │   Search        │
                       └─────────────────┘
```

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- Docker & Docker Compose (optional)
- Google Gemini API key

### Option 1: Local Development

1. **Backend Setup**
   ```bash
   # Create virtual environment
   # Voice FAQ Agent

   A lightweight demo of an AI-powered voice FAQ system that accepts text and voice questions about organizational policies (HR/IT/general) and returns grounded answers with citations when available.
.

   ## Implemented features

   - Voice and text questions: send text questions to `/voice/process` or record audio and upload to `/voice/upload-audio`.
   - Retrieval-Augmented Generation (RAG): the backend performs a similarity search over indexed documents and builds context for the generative model.
   - Document listing and upload: simple endpoints to list documents and upload PDFs (upload is restricted to admin in the demo).
   - Local/demo authentication: simple in-memory users and demo tokens (see "Default credentials" below).
   - Audio response: when the backend provides an audio file the frontend can play it; the frontend also includes a browser TTS fallback for assistant text replies.
   - Conversation history: the frontend persists chat history to localStorage per user (no server-side conversation DB in the demo).

   ## Tech stack

   - Backend: FastAPI, Uvicorn
   - Generative model integration: `google-generativeai` (Gemini) via `langchain-google-genai` (calls to Gemini are used if an API key is configured)
   - Vector store / embeddings: ChromaDB (`chromadb`) and Google Generative AI embeddings (via `langchain-google-genai`)
   - Document parsing: PyPDF2, python-docx
   - Audio/STT/TTS utilities: `speechrecognition`, `gtts`, `pydub` and a small `voice_service` wrapper
   - Async file handling: `aiofiles`
   - Frontend: React (Create React App), Tailwind CSS, Axios, lucide-react icons, react-hot-toast

   Dependencies used by the project are listed in `backend/requirements_simple.txt` and `frontend/package.json`.

   ## API (key endpoints implemented)

   - `GET /` — health/info endpoint
   - `GET /health` — simple health check
   - `POST /auth/login` — demo login (returns a simple demo token)
   - `GET /auth/profile` — returns the current demo user (via demo token or default demo mode)
   - `POST /voice/process` — process a text question (returns answer, citations, confidence, optional audio_url)
   - `POST /voice/upload-audio` — accept an uploaded audio file, transcribe, run RAG, and (when available) produce TTS audio for the answer
   - `GET /documents` — list documents available to the service (includes uploaded PDFs in the `uploads/` folder)
   - `POST /documents/upload` — upload a document (in demo only admin can upload)
   - `GET /documents/{id}/download` and `/view` — download or inline-view a stored document

   ## Default/demo credentials

   The backend uses a simple in-memory user store for demo purposes. The following demo accounts are created in code (`main_simple.py`):

   - Admin: `admin@company.com` / `admin123`
   - HR: `hr@company.com` / `hr123`
   - Employee: `employee@company.com` / `emp123`

   The demo also accepts simple demo tokens (e.g. `admin-token`, `hr-token`, `emp-token`) so the frontend can call the API in demo mode.

## Quick start (local development)

### Setup (Python venv & Node modules)

This repository does not include the `venv` (Python virtual environment) or `node_modules` (frontend dependencies) folders, as these are large and should be generated locally.

### Backend: Create Python virtual environment

Open PowerShell and run:

```powershell
cd "<repo-root>\backend"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r ..\requirements_simple.txt
```

This will create a `.venv` folder and install all required Python packages for the backend.

### Frontend: Install node modules

Open PowerShell and run:

```powershell
cd "<repo-root>\frontend"
npm install
```

This will generate the `node_modules` folder and install all frontend dependencies as specified in `package.json`.

---

These steps assume you're on Windows (PowerShell). Adjust commands for other shells/OS as needed.

   1) Backend

   ```powershell
   cd "..\backend"
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r ..\requirements_simple.txt

   # (optional) set GEMINI/Google generative AI key if available
   $env:GEMINI_API_KEY = "your-gemini-key"

   # Run the demo FastAPI app
   python main_simple.py

   # The API will be available at http://0.0.0.0:8000
   ```

   2) Frontend

   ```powershell
   cd ..\frontend
   npm install
   npm start

   # The frontend dev server runs at http://localhost:3000 and proxies API calls to http://localhost:8000
   ```

   Notes:
   - If you do not configure a Gemini (Google generative) API key the backend will still run; in that case the generative calls will return fallback messages indicating no API key is configured.
   - Document indexing in this demo is lightweight: on first run the code attempts to index sample PDF files from `uploads/` into a local Chroma collection. If no PDFs are present, the list endpoint falls back to listing PDF files from that folder.

   ## Project structure (short)

   ```
   Model1/
   ├─ backend/              # FastAPI app and backend services (main_simple.py)
   ├─ frontend/             # React app (Create React App)
   ├─ chroma_simple/        # local Chroma DB files used by demo indexing
   ├─ uploads/              # example PDF files and uploaded documents
   └─ requirements_simple.txt
   ```

# Agentic AI-Based Intelligent Knowledge Discovery and Fact Verification System Using Big Data and Knowledge Graphs

A complete, software-only academic research and fact-verification platform built with **FastAPI**, **React + Vite + Tailwind CSS**, **Google Gemini API**, **Sentence-Transformers + FAISS**, **NetworkX Knowledge Graphs**, **SQLite**, and **ReportLab**.

---

## Key Capabilities

1. **Multi-Format Document Ingestion & Big Data Pipeline**
   - Upload and validate **PDF** (`PyMuPDF`), **DOCX** (`python-docx`), and **TXT** files (with page tracking).
   - Modular concurrent batch pipeline with an optional **Apache Spark (PySpark)** distributed processing extension.
2. **Multi-Agent AI Workflow**
   - **Document Ingestion Agent**: Extracts page-level text, splits overlapping chunks, generates `all-MiniLM-L6-v2` embeddings, and indexes them in **FAISS**.
   - **Fact Extraction Agent**: Extracts structured factual statements (`subject`, `attribute`, `value`, source page, confidence).
   - **Entity Recognition Agent**: Identifies `PERSON`, `ORGANIZATION`, `LOCATION`, `DATE`, `METRIC`, `EVENT`, and `CONCEPT` entities and semantic relationships.
   - **Knowledge Graph Agent**: Builds and synchronizes a persistent **NetworkX** `MultiDiGraph` (designed behind a clean adapter for future Neo4j migration).
   - **Fact Verification Agent**: Compares statements across documents side-by-side to classify claims as **Supported**, **Contradicting**, or **Insufficient Evidence** without blindly assuming either source is correct.
   - **Research Assistant Agent**: Grounded RAG Q&A with clickable `[Document, p. X]` citations, conflict surfacing, and automatic insufficient-evidence refusal.
   - **Report Generation Agent**: Generates downloadable multi-section **PDF** reports via **ReportLab**.
3. **Explainable AI (XAI)**
   - Every verification verdict and assistant reply includes retrieved evidence passages, source document names, page numbers, similarity scores, confidence methodology, and step-by-step traces.

---

## Project Folder Structure

```text
Intelligent-Knowledge-Discovery/
├── .env.example
├── .gitignore
├── README.md
├── sample_dataset/               # Synthetic academic test dataset (PDF, DOCX, TXT)
├── backend/
│   ├── requirements.txt
│   ├── generate_samples.py
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── api/                  # REST endpoints (dashboard, documents, graph, verification, assistant, reports, settings)
│   │   ├── services/             # Parsers, chunker, embeddings, FAISS, Gemini provider, NetworkX KG, PySpark adapter, ReportLab
│   │   └── agents/               # Multi-agent orchestrator, extraction, verification, and grounded RAG assistant
│   ├── data/                     # Persistent SQLite DB, uploads, FAISS index, graph JSON, generated PDFs
│   └── tests/                    # Pytest offline & optional live-Gemini tests
└── frontend/
    ├── package.json
    └── src/
        ├── api/client.js
        ├── components/
        └── pages/                # 9 functional pages (Dashboard, Upload, Library, Analysis, Graph, Verification, Assistant, Reports, Settings)
```

---

## Quick Start Guide (Windows PowerShell)

### 1. Configure Your Google Gemini API Key (One-Time Setup)
1. Get a free-tier API key from Google AI Studio: https://aistudio.google.com/apikey
2. Copy `.env.example` to `.env` in the project root:
   ```powershell
   Copy-Item .env.example .env
   ```
3. Open `.env` and paste your key:
   ```env
   GEMINI_API_KEY=your_actual_gemini_api_key_here
   GEMINI_MODEL=gemini-2.5-flash
   ```
   *(Or start the app first and enter your key directly in the **Settings** page—it saves securely into `.env` on the backend and is never exposed to frontend JavaScript.)*

> **Note:** All non-LLM features (PDF/DOCX/TXT upload, text extraction, chunking, FAISS embeddings, NetworkX Knowledge Graph, deterministic conflict detection, and PDF reports) work even before configuring the API key!

### 2. Start the Backend Server
Open Terminal 1 in `Intelligent-Knowledge-Discovery`:
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Wait until you see: `Uvicorn running on http://127.0.0.1:8000`.

### 3. Start the Frontend Web App
Open Terminal 2 in `Intelligent-Knowledge-Discovery`:
```powershell
cd frontend
npm run dev
```
Open your browser and visit: **http://localhost:5173**

---

## Testing the System

### 1. Automated Backend Tests (`pytest`)
Run all offline tests (extraction, chunking, FAISS, NetworkX KG, contradiction detection, RAG refusal, FastAPI endpoints, PDF generation):
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
*(The live Gemini connectivity test is automatically skipped unless `GEMINI_API_KEY` is configured in `.env`.)*

### 2. Interactive Academic Demo Flow
1. Open **http://localhost:5173**.
2. On the **Dashboard**, click **Load & Analyze Sample Dataset** (loads synthetic PDF, DOCX, and TXT files containing corroborating facts and deliberate contradictions such as founding year `2010` vs `2012` and solar efficiency `24.8%` vs `21.4%`).
3. Explore **Knowledge Graph** to inspect entities and relationships across documents.
4. Open **Fact Verification** to view side-by-side contradictions and click citations to inspect exact source pages.
5. Open **AI Research Assistant** to ask questions with grounded citations and Explainable AI traces.
6. Open **Reports** to generate and download a complete PDF report.

---

## Optional: Apache Spark (PySpark) Scaling Extension
By default, the Big Data pipeline runs a multi-worker concurrent engine requiring zero cluster setup. To test the optional PySpark adapter:
1. Install `pyspark` inside `backend\.venv` (requires Java 11/17).
2. Enable **Apache Spark Extension** on the **Settings** page or set `SPARK_ENABLED=true` in `.env`.

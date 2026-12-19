# summarAIz — Turn information into knowledge

A local-first document summarization and knowledge extraction workspace. This release includes a React/Vite UI and FastAPI backend.

## Features in this release
- Upload multiple PDF, DOCX, TXT, Markdown, XLSX/XLSM, CSV, PPTX, HTML, JSON, XML and RTF files.
- Extract text while retaining basic source structure (PDF page labels, presentation slide labels, workbook sheet labels, and document tables).
- Paste text directly.
- Generate short, medium and detailed summaries. The default summarizer is a lightweight extractive baseline, so the app works without downloading a model.
- Optional Hugging Face BART summarization (see AI model section).
- Generate study notes with key points, definition-like sentences and important terms.
- Ask questions against a selected document and see matching source excerpts. This is lexical retrieval, not a guaranteed generative answer.
- Save document history locally in SQLite.
- Export summaries and source text to TXT, Markdown, DOCX and PDF.
- Emerald/dark pixel-inspired interface.

## Requirements
- Windows 10/11
- Python 3.10–3.12 recommended
- Node.js 18 or newer (npm included)
- Internet connection for installing packages and optional model download

## Quick start (Windows)
1. Extract this ZIP to a folder, e.g. `C:\Users\YOUR_NAME\Projects\summarAIz`.
2. Install Python and Node.js if not already installed.
3. Double-click `setup_windows.bat` and wait for installation to finish.
4. Double-click `run_backend.bat`. Keep its window open.
5. Double-click `run_frontend.bat`. Keep its window open.
6. Open http://localhost:5173 in your browser.
7. API documentation is available at http://127.0.0.1:8000/docs.

If Windows blocks a script, open PowerShell in the project folder and run:
```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
cd frontend
npm.cmd install
npm.cmd run dev
```
Run the backend in a second PowerShell window from the project root:
```powershell
.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

## Optional BART model
The default extractive summarizer is intentionally enabled out of the box. To enable BART, create a `.env` file in the project root (copy `.env.example`) and set `USE_BART=1`. The first summary request downloads `facebook/bart-large-cnn`, which is several GB including model dependencies and may use substantial memory. This initial implementation runs the model on CPU for broad compatibility. GPU/CUDA acceleration is not enabled by default. Set `USE_BART=0` to return to the lightweight summarizer.

## Supported file formats and limitations
| Format | Support | Notes |
|---|---|---|
| PDF | Yes | Text PDFs via PyMuPDF; scanned image-only PDFs need OCR and are not OCR-processed in this release. |
| DOCX | Yes | Paragraphs and tables. |
| XLSX / XLSM | Yes | Workbook sheets and cell values. |
| PPTX | Yes | Slide text and tables. |
| TXT / MD / CSV / HTML / JSON / XML / RTF | Yes | Text extraction. |
| Legacy DOC / XLS / PPT | Not direct | Convert to DOCX/XLSX/PPTX first. |
| Images / EPUB | Not included | OCR and EPUB support are future extensions. |

## Project structure
```text
summarAIz/
├── backend/app/       # FastAPI, parsers, summarization, SQLite
├── frontend/src/      # React workspace UI
├── requirements.txt
├── setup_windows.bat
├── run_backend.bat
├── run_frontend.bat
└── README.md
```

## GitHub upload
Create an empty GitHub repository named `summarAIz`, then from this folder run:
```powershell
git init
git add .
git commit -m "Initial commit - summarAIz"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/summarAIz.git
git push -u origin main
```
The `.gitignore` excludes virtual environments, local databases, uploads, exports, secrets and model files. Never commit API keys or private documents.

## Privacy and security
This app is designed for local use. Uploaded files are parsed and stored as extracted text in a local SQLite database. It does not authenticate users or provide multi-user isolation. Do not expose the development server to the public internet or upload confidential documents to a shared machine.

## Current release scope
This is a complete runnable foundation, not a production-grade enterprise document AI system. The summarizer and Q&A are baseline implementations; Q&A uses keyword overlap and source excerpts, not a vector database/RAG generation model. OCR, FAISS embeddings, asynchronous job queues, multi-document synthesis, advanced formula/chart understanding, user accounts, and cloud deployment are not included yet.

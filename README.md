# summarAIz

### Turn information into knowledge.

**summarAIz** is a local-first AI document summarization workspace that transforms lengthy documents into clear, structured summaries using locally running language models.

Built with React, FastAPI, Python, and Ollama, it brings document processing and AI-powered summarization together without depending on a hosted AI API.

---

## Project Status

**Current Version:** v1.0.0

summarAIz is actively being developed. The current release supports local AI-powered document summarization using Qwen 2.5 7B and Ollama.

Contributions, suggestions, and improvements are welcome!

## Features

- **Multiple document formats:** Upload PDF, DOCX, TXT, Markdown, XLSX, XLSM, CSV, PPTX, HTML, JSON, XML, and RTF files.
- **AI-powered summarization:** Generate Short, Medium, and Detailed summaries.
- **Local AI inference:** Run Qwen 2.5 7B through Ollama on your own machine.
- **Hierarchical summarization:** Process long documents in chunks and progressively combine the results.
- **Structure-aware extraction:** Preserve useful document structure, including PDF page labels, presentation slides, spreadsheet sheets, and tables.
- **Mathematical expression preservation:** Retain extracted mathematical expressions in the generated summary.
- **Document history:** Store processed documents and summaries locally using SQLite.
- **Export options:** Export summaries as TXT, Markdown, DOCX, and PDF.

## Tech Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite, JavaScript |
| Backend | Python, FastAPI |
| AI model | Qwen 2.5 7B |
| Model runtime | Ollama |
| Document processing | PyMuPDF, python-docx, openpyxl, python-pptx |
| Database | SQLite |
| API communication | REST |

## Architecture

```text
                 summarAIz
                     |
          +----------+----------+
          |                     |
       Frontend              Backend
      React + Vite            FastAPI
          |                     |
          |              Document Parser
          |                     |
          |              Text Extraction
          |                     |
          |              Chunk Processing
          |                     |
          |              Ollama API
          |                     |
          |               Qwen 2.5 7B
          |                     |
          |              Summary Generation
          |                     |
          +----------+----------+
                     |
              SQLite Database
                     |
              Export Summaries
```

## Requirements

- Windows 10/11
- Python 3.10 or newer (use a version supported by the project dependencies)
- Node.js and npm
- Ollama
- Sufficient RAM and available disk space for the selected model

## Installation and Setup

### 1. Clone the repository

```powershell
git clone https://github.com/varen999/summarAiz.git
cd summarAiz
```

### 2. Set up the application

Run:

```powershell
.\setup_windows.bat
```

This prepares the Python environment and installs the project dependencies.

### 3. Install Ollama and download the model

Install Ollama from:

https://ollama.com/

Then run:

```powershell
ollama pull qwen2.5:7b
```

### 4. Configure environment variables

Create a `.env` file in the project root using `.env.example` as a reference.

The default configuration uses:

```env
SUMMARY_PROVIDER=ollama
OLLAMA_MODEL=qwen2.5:7b
OLLAMA_HOST=http://127.0.0.1:11434
OLLAMA_NUM_CTX=6144
OLLAMA_TIMEOUT=900
OLLAMA_TEMPERATURE=0.15
ALLOW_EXTRACTIVE_FALLBACK=0
```

### 5. Start the backend

From the project root:

```powershell
.\run_backend.bat
```

### 6. Start the frontend

Open another terminal in the project root:

```powershell
.\run_frontend.bat
```

### 7. Open summarAIz

Visit:

**http://localhost:5173**

The backend API documentation is available at:

**http://127.0.0.1:8000/docs**

## How Summarization Works

summarAIz uses a hierarchical summarization pipeline:

1. **Document extraction:** Extract text and useful structural information from the uploaded document.
2. **Chunking:** Divide long documents into manageable text segments.
3. **Chunk summarization:** Generate an initial summary for each segment using Qwen 2.5.
4. **Hierarchical reduction:** Combine intermediate summaries to preserve information across the document.
5. **Final synthesis:** Generate the requested Short, Medium, or Detailed summary.
6. **Export:** Save the generated summary in the preferred format.

## Supported File Formats

| Format | Support |
|---|---|
| PDF | Text extraction |
| DOCX | Paragraphs and tables |
| XLSX / XLSM | Workbook sheets and cell values |
| PPTX | Slide text and tables |
| TXT / MD | Text extraction |
| CSV | Tabular data |
| HTML | Text and structural extraction |
| JSON / XML | Structured text extraction |
| RTF | Text extraction |

**Note:** Scanned image-only PDFs require OCR, which is not included in the current implementation. Legacy DOC, XLS, and PPT files should be converted to their modern formats first.

## Privacy

summarAIz is designed for local use.

- Document processing runs on your machine.
- AI inference uses your locally running Ollama instance.
- Document history is stored in a local SQLite database.
- No hosted AI API is required for the default summarization workflow.

The application does not currently provide user authentication or multi-user isolation. Avoid exposing the development server publicly or processing confidential documents on shared machines.

## Current Limitations

- Scanned PDF OCR is not currently supported.
- Summary quality depends on the selected model and document structure.
- Complex charts, diagrams, and visual layouts may not be fully understood from extracted text.
- Large documents can require significant memory and processing time.
- The current application is intended for local use, not production multi-user deployment.

## Future Improvements

- OCR support for scanned documents.
- Improved extraction of tables, equations, and diagrams.
- Semantic search and retrieval-augmented generation.
- Cross-document summarization.
- Advanced document analytics.
- User authentication and cloud deployment.

---

## Author

**Varenya**

GitHub: https://github.com/varen999

---

*Built as a project exploring local AI, document understanding, and intelligent information extraction.*

## Project Status

**Current Version:** v1.0.0

summarAIz is actively being developed. The current release supports local AI-powered document summarization using Qwen 2.5 7B and Ollama.

Contributions, suggestions, and improvements are welcome!

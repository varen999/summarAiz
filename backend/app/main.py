from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes import router
from app.database import init_db

app = FastAPI(title="summarAIz API", version="1.0.0", description="Universal document summarization and knowledge extraction")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(router, prefix="/api")

@app.on_event("startup")
def startup():
    init_db()

@app.get("/")
def root(): return {"name":"summarAIz", "status":"online", "docs":"/docs"}

@app.get("/health")
def health(): return {"status":"ok"}

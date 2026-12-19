"""Manual real-model benchmark.  This script is never used by unit tests.

Run from the project root after installing the model dependencies:
    .venv\\Scripts\\python.exe backend\\benchmarks\\benchmark_models.py
"""

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("USE_BART", "1")
os.environ.setdefault("ALLOW_EXTRACTIVE_FALLBACK", "0")

from app import ai


SAMPLE = """
QUANTUM COMPUTING

Quantum computers use qubits, which can represent superpositions of states.
Quantum gates transform those states and measurement produces classical outcomes.

LINEAR ALGEBRA

A nonzero vector v is an eigenvector of A when A v = lambda v. Eigenvalues help
describe how a transformation scales important directions in a vector space.

ERROR CORRECTION

Quantum error correction distributes information across physical qubits so that
errors can be detected without directly measuring the protected logical state.
""".strip()


def memory_report(torch):
    if not torch.cuda.is_available():
        return {"device": "cpu"}
    return {
        "device": torch.cuda.get_device_name(0),
        "allocated_mb": round(torch.cuda.memory_allocated(0) / 1024**2, 1),
        "reserved_mb": round(torch.cuda.memory_reserved(0) / 1024**2, 1),
    }


def main():
    try:
        import torch
    except ImportError:
        print("BENCHMARK BLOCKED: torch is not installed in this environment.")
        return 2

    print("PyTorch:", torch.__version__)
    print("CUDA available:", torch.cuda.is_available())
    print("Memory before load:", memory_report(torch))
    started = time.perf_counter()
    try:
        tokenizer, model, device = ai._load_summary_model()
    except ai.SummarizationError as exc:
        print("MODEL LOAD FAILED:", exc)
        return 2
    print("Model:", os.getenv("BART_MODEL", "facebook/bart-large-cnn"))
    print("Device:", device)
    print("Load seconds:", round(time.perf_counter() - started, 2))
    print("Memory after load:", memory_report(torch))
    for mode in ("short", "medium", "detailed"):
        started = time.perf_counter()
        summary = ai.summarize(SAMPLE, mode)
        print({
            "mode": mode,
            "seconds": round(time.perf_counter() - started, 2),
            "words": len(summary.split()),
            "summary": summary,
        })
    print("Memory after inference:", memory_report(torch))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

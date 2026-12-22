# Local embeddings and hybrid retrieval

## Architecture changes

- Ollama is no longer needed for embeddings.
- FastEmbed runs the multilingual ONNX embedding model locally in the API process.
- ChromaDB remains the persistent vector store.
- Existing service-section chunks are retained; they are not arbitrarily split into smaller fragments.
- Retrieval combines dense vector candidates with a BM25 lexical signal.
- Answers continue to be rendered from the original services source, not generated from chunk text.
- Exact/fuzzy service-name matches and context-only follow-ups are handled before embedding inference.
- Release 1.0.0 remains untouched. Release 1.1.0 is a separate draft with a separate Chroma directory.

## Model

The selected model is `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dimensions), available in FastEmbed's dense model registry. The previous release uses Ollama/BGE-M3 (1024 dimensions); the two indexes are not interchangeable.

The first run downloads model files. Later runs use `storage/models/fastembed`. For offline deployment, copy the exact model cache to the target machine before starting the API.

## Windows / Python 3.11

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m scripts.rebuild_index --version 1.1.0
$env:KNOWLEDGE_RELEASE = "1.1.0"
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open:
- Menu/chat test page: http://127.0.0.1:8000/test/menu.html
- Widget demo: http://127.0.0.1:8000/widget/demo.html
- API docs: http://127.0.0.1:8000/docs

## Automated tests

```powershell
python -m pytest -q
```

## Manual Arabic evaluation

Test:
- `محلولة`
- `محلولية كيف أقدم؟`
- `شو الأوراق والرسوم لتصريح حفر؟`
- `قديش الرسوم؟` without context (must ask which service)
- Select a service, then ask `قديش الرسوم؟` (must use previous service)
- `شو الطقس اليوم؟` (must not invent a service)
- Similar service names such as digging permit vs debris-transport permit (must clarify when evidence is close)

## Release safety

The new model's similarity distances are not calibrated by the old BGE-M3 thresholds. Release 1.1.0 remains draft. Evaluate representative valid, ambiguous, typo, and out-of-scope Arabic queries before promotion. Do not mark the release active based only on passing unit tests.

Chroma data is not committed to Git. Build the new index locally or on each deployment host. Release 1.0.0 and its Chroma directory are preserved.

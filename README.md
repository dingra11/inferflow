# InferFlow — Inference studio

**Local-development engineering project** · v2 · [Architecture](docs/ARCHITECTURE.md) · [Operations](docs/OPERATIONS.md)

OpenAI-shaped HTTP gateway, least-load worker selection and bounded static batching.

## Product interface

The dashboard is responsive, uses native HTML/CSS/JavaScript with no frontend build step, and calls live backend endpoints. Visit `http://localhost:8100` after starting the project. Counters are measured locally; no sample metrics are hardcoded.

## Architecture

```text
Browser → FastAPI gateway → health probes / least-load selection
                        → worker 1 / worker 2 → batch queue → model engine
                        ← NDJSON tokens ← decoder
Browser ← SSE or JSON response ← gateway
```

## Repository structure

| Path | Responsibility |
|---|---|
| `backend/gateway.py` | API, health probes, least-load scheduling, streaming |
| `backend/worker.py` | Engine, token decoding and bounded batch scheduler |
| `tests/test_e2e.py` | Multi-worker requests, auth, streaming and failure |
| `frontend/index.html` | Accessible dashboard markup |
| `frontend/assets/style.css` | Project-specific visual system and responsive layout |
| `frontend/assets/app.js` | API client and interactive rendering |
| `docs/` | Architecture, operations and limitations |
| `scripts/` | Local validation helper |
| `Dockerfile`, `compose.yml` | Local container packaging |
| `README.md` | Setup, workflow, limitations |

## Walkthrough

1. Confirm the worker cards show two reachable workers.
2. Submit a prompt in streaming mode; inspect first-text and elapsed timings.
3. Repeat in JSON mode and compare the response shape.
4. Configure a compatible pretrained model separately for actual generation. Demo outputs are echoes, not AI responses.

## Configuration

| Variable | Purpose | Default |
|---|---|---|
| `MODEL_ID` | Hugging Face model identifier or `demo` | `demo` |
| `MODEL_DEVICE` | CPU, MPS or CUDA | `cpu` |
| `WORKERS` | Comma-separated worker URLs | local 8101–8102 |
| `INFERFLOW_API_KEY` | Optional bearer secret | unset |

## Setup, API usage and implementation limits


Architecture: FastAPI gateway -> health probes + bounded least-load scheduling -> two independent HTTP model workers -> bounded static batching queue (up to 4 requests, 25 ms collection) -> NDJSON generated text -> OpenAI-shaped SSE or JSON response. Workers load the model once. Real mode uses greedy autoregressive batched decoding with KV cache, for compatible Hugging Face causal LMs. The gateway exposes basic metrics, optional bearer key and a browser streaming console.

## Local setup

```sh
pip install -r requirements.txt
# Run in separate terminals:
python -m uvicorn worker:app --port 8101
python -m uvicorn worker:app --port 8102
python -m uvicorn gateway:app --port 8100
```

Or `docker compose up --build`. Open http://localhost:8100 or `/docs`.

```sh
curl -N http://localhost:8100/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"inferflow","messages":[{"role":"user","content":"Explain LRU"}],"stream":true}'
python tests/test_e2e.py
python benchmark.py --requests 20 --clients 8
```

For real model inference, install `pip install -r requirements-model.txt`, export `MODEL_ID=HuggingFaceTB/SmolLM2-135M-Instruct` and `MODEL_DEVICE=cpu` (or `mps` on compatible Mac, `cuda` on a configured NVIDIA system), then launch workers. For Docker CPU model mode: `REAL_MODEL=1 MODEL_ID=HuggingFaceTB/SmolLM2-135M-Instruct docker compose up --build`. Model downloads require internet. Start with one worker (`WORKERS=http://127.0.0.1:8101` on gateway) if memory is limited. The prompt format is simple role-prefixed text, not a model-specific chat template. Model quality, tokenizer output, KV-cache compatibility and accelerator support vary. API is a subset, not a drop-in complete OpenAI implementation.

Endpoints: GET /health, /metrics, /v1/models; POST /v1/chat/completions. `INFERFLOW_API_KEY` protects completions only. Health checks and scheduling are process-local; no Redis/Celery, durable jobs, token-level usage accounting, continuous batching, full cancellation or automatic retry. Gateway disconnects close upstream streams; already queued or running model work can still finish. Demo mode is deterministic text streaming, never real model generation. Do not publish demo throughput as GPU inference performance.


## Engineering validation

Run `./scripts/check.sh` from this directory after installing the documented dependencies. From the full suite, `scripts/test_browser.py` exercises actual dashboard interactions against running services; use disposable local data. See the suite's TEST_REPORT.md for verified configurations. Do not present optional external integrations as tested until you run them yourself.

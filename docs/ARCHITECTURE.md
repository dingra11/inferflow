# Architecture: Inference studio

OpenAI-shaped HTTP gateway, least-load worker selection and bounded static batching.

```text
Browser → FastAPI gateway → health probes / least-load selection
                        → worker 1 / worker 2 → batch queue → model engine
                        ← NDJSON tokens ← decoder
Browser ← SSE or JSON response ← gateway
```

## Implementation boundaries

| Module | Responsibility |
|---|---|
| `backend/gateway.py` | API, health probes, least-load scheduling, streaming |
| `backend/worker.py` | Engine, token decoding and bounded batch scheduler |
| `tests/test_e2e.py` | Multi-worker requests, auth, streaming and failure |

The browser consumes the same APIs as programmatic clients. It does not simulate backend results. State specific to the dashboard (selected tab, filters, session log) lives in the browser; durable or authoritative state remains in the service. Native JavaScript keeps dependencies small and avoids a separate build server. See the README for consistency, security and scaling limitations.

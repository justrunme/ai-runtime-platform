# AI Runtime Platform

OpenAI-compatible execution plane on Kubernetes.

[![CI](https://github.com/justrunme/ai-runtime-platform/actions/workflows/ci.yaml/badge.svg?branch=main)](https://github.com/justrunme/ai-runtime-platform/actions/workflows/ci.yaml)
[![Release](https://github.com/justrunme/ai-runtime-platform/actions/workflows/release.yaml/badge.svg)](https://github.com/justrunme/ai-runtime-platform/actions/workflows/release.yaml)
[![Supply Chain](https://img.shields.io/badge/supply%20chain-SBOM%20%2B%20cosign%20%2B%20Trivy-2E7D32.svg)](.github/workflows/release.yaml)
[![License: MIT](https://img.shields.io/badge/license-MIT-0B7285.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB.svg)](pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-gateway-009688.svg)](app/gateway/main.py)
[![OpenAI API](https://img.shields.io/badge/OpenAI--compatible-chat%20completions-111827.svg)](docs/runtime-decision-engine.md)
[![vLLM](https://img.shields.io/badge/vLLM-GPU%20serving-5B5FC7.svg)](charts/vllm-runtime)
[![KServe](https://img.shields.io/badge/KServe-InferenceService-326CE5.svg)](deploy/kserve/qwen-inferenceservice.yaml)
[![KEDA](https://img.shields.io/badge/KEDA-queue%20autoscaling-1E88E5.svg)](deploy/keda/vllm-scaledobject.yaml)
[![OpenTelemetry](https://img.shields.io/badge/OpenTelemetry-traces%20%2B%20metrics-F5A800.svg)](deploy/observability/otel-collector.yaml)
[![GitOps](https://img.shields.io/badge/GitOps-Argo%20CD-EF7B4D.svg)](gitops/argocd/application.yaml)
[![Case study](https://img.shields.io/badge/case-justrunme.com-111111)](https://justrunme.com/cases/ai-runtime-execution-plane/)
[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/justrunme/ai-runtime-platform/badge)](https://securityscorecards.dev/viewer/?uri=github.com/justrunme/ai-runtime-platform)

Evidence: [docs/EVIDENCE.md](docs/EVIDENCE.md)

Case study: [AI Runtime Platform](https://justrunme.com/cases/ai-runtime-execution-plane/) · [Andrey Lesnikov](https://justrunme.com/)

## What it does

- Provides an OpenAI-compatible FastAPI gateway with health-, latency-, and cost-aware routing
- Enforces Control Plane decisions on the request path and emits runtime verification evidence
- Includes vLLM / KServe serving examples, KEDA scaling manifests, and OpenTelemetry wiring

## Why

- A gateway should decide *how* to execute (route, canary, fallback), not only proxy to one backend
- Execution-plane concerns stay paired with the [AI Infrastructure Control Plane](https://github.com/justrunme/ai-infra-control-plane)

## Quickstart

```bash
make validate
```

See [docs/demo-flow.md](docs/demo-flow.md) for the local demo path.

## Architecture

```mermaid
flowchart LR
  Client[OIDC client] --> GW[app/gateway FastAPI]
  GW --> CP[Control Plane decide]
  GW --> Route[route / canary / fallback]
  Route --> vLLM[charts/vllm-runtime]
  Route --> KS[deploy/kserve]
  GW --> OTel[deploy/observability]
  GitOps[gitops/argocd] --> GW
  CI[.github/workflows/ci.yaml] --> Rel[release.yaml]
```

## On justrunme.com

This repository is the public evidence base for:

| Case | URL |
| --- | --- |
| **AI Runtime Platform** (primary) | https://justrunme.com/cases/ai-runtime-execution-plane/ |
| Cloud-Native AI Gateway | https://justrunme.com/cases/cloud-native-ai-gateway/ |
| LLM Infrastructure Runtime | https://justrunme.com/cases/llm-infrastructure-runtime/ |

Read more:

- [LLM inference on Kubernetes](https://justrunme.com/llm-inference-kubernetes/)
- [KServe vs vLLM](https://justrunme.com/guides/kserve-vs-vllm/)
- [vLLM autoscaling with KEDA](https://justrunme.com/guides/vllm-autoscaling-keda/)
- [OpenTelemetry for LLM observability](https://justrunme.com/guides/opentelemetry-llm-observability/)

Site: [justrunme.com](https://justrunme.com/) · Author: [Andrey Lesnikov](https://justrunme.com/about/)

> **Execution Plane v2.4** of the [AI Infrastructure OS](https://github.com/justrunme/ai-infra-control-plane/blob/main/docs/product-roadmap.md) — stable closed-loop contract: authenticate → ask Control Plane → route → execute → observe → prove.

Current release: **Runtime v2.5.1**  
Recommended pair: **Control Plane v2.5.x + Runtime v2.4.x**

```text
OIDC Client
  → Runtime admission (global + tenant)
  → Inference budget reserve (tokens × price, fail-closed)
  → Control Plane signed decision (+ local request-digest bind)
  → Model / MCP execution
  → Budget settle + enforcement evidence headers
  → Usage event
  → Runtime verification (/v1/runtime/verify)
```

This repository is the **Execution Plane**: routing, shared-state HA, observed streaming, Control Plane enforcement evidence, runtime verify, tenant isolation, MCP transport, and usage events. See [closed-loop contract](docs/closed-loop-contract.md), [auth boundary](docs/auth-boundary.md), [compatibility](docs/compatibility.md), [compatibility policy](docs/compatibility-matrix.md), [platform e2e](deploy/e2e/README.md), and [upgrade guide](docs/upgrade-guide.md).

## Inference Budget Guard

Before `/v1/chat/completions` executes, the gateway can **atomically reserve** estimated cost (`tokens × price`) against a per-tenant or per-key window budget (Redis Lua or in-process lock). Over-budget requests are refused (`429`); store/policy failures **fail closed** (`503`). Off by default (`INFERENCE_BUDGET_ENABLED`). After the request, the reservation is **settled** to actual priced usage (unused estimate refunded; unknown usage is charged at the estimate). Soft-warning threshold emits `X-AI-Budget-Warning` without denying.

Design: [docs/budget-guard.md](docs/budget-guard.md) · Evidence: [docs/EVIDENCE.md](docs/EVIDENCE.md) (regenerate with `python scripts/generate_budget_evidence.py`). Claims are **on this test suite / this setup** only — estimates can differ from actual usage, and settlement can lag.

## Platform Signals

| Runtime path | Production controls | Operational evidence |
| --- | --- | --- |
| OpenAI-compatible FastAPI gateway | Health-aware, fallback, canary, cost-aware routing, and governance enforcement | Recorded failover run and local response captures |
| Inference budget guard | Atomic reserve / settle, fail-closed store errors, per-tenant & per-key budgets | Multiprocess concurrency tests against a real Redis service in CI, negative tests; ASC-shaped decision envelopes |
| MCP + intent | Governed evaluate-tool then optional Streamable HTTP `tools/call`; `/v1/intent/resolve` | Requires Control Plane unless `MCP_ALLOW_UNGOVERNED` for demos |
| vLLM and KServe serving examples | GPU scheduling, probes, ServiceMonitor, KEDA queue scaling | Helm, Kustomize, kubeconform, and Docker CI gates |
| OpenTelemetry and Prometheus metrics | Request IDs, traces, routing labels, tenant attribution, fallback and cost metrics | Grafana dashboard, OTLP collector, signed release image |

## Architecture at a glance

| Local demo | Production runtime | Router intelligence |
| --- | --- | --- |
| Ollama + Docker Compose + CPU | vLLM / KServe / GPU / KEDA / Argo CD | Canary / fallback / health / cost |

Start with the [30-second demo flow](docs/demo-flow.md), inspect the [full architecture](docs/architecture.md), or read the [runtime decision engine](docs/runtime-decision-engine.md). The decision loop combines route policy with health, latency, and configured cost to select a backend and makes that decision visible in every completion response.

## Why this is not another LLM proxy

Most simple LLM gateways forward a request to one configured backend. This project models the gateway as an LLM service mesh: the request path becomes a runtime decision point.

```text
Request
  -> health score
  -> latency score
  -> cost score
  -> route policy
  -> canary / fallback guardrails
  -> selected model backend
```

| Basic proxy | AI Runtime Platform |
| --- | --- |
| Static upstream | Policy-driven backend selection |
| One model target | Virtual model aliases and weighted routes |
| Failure after timeout | Health-aware preemptive rerouting |
| No cost context | Per-request estimated cost attribution |
| Hidden routing | `selected_backend`, `routing_reason`, `health_score`, `fallback_used` |

## Runtime Platform Demo

The gateway behaves like an inference runtime router, not a static proxy: every request is evaluated against route policy, backend health, latency, fallback protection, and configured model cost.

![Terminal recording: the primary model is killed, requests move to the fallback, then return after a restart](docs/assets/failover-demo.svg)

A real run, not an animation: two models served by llama.cpp on a CPU, with the gateway in front. The primary is killed with `kill -9`. Request 3 still tries it and is retried on the fallback, requests 4 and 5 skip it because its health score is 0, and traffic returns once it recovers. Prices are example values from the script. Reproduce it with [`scripts/failover_demo.py`](scripts/failover_demo.py) ([raw recording](docs/assets/failover-demo.cast)).

| Routing mode | What it does |
| --- | --- |
| Canary | Stable `X-Request-ID` based 90/10 canary routing between Qwen and Llama. |
| Fallback | Automatic failover when the primary model backend is unavailable. |
| Health-aware | Preemptive routing away from a backend with a low health score. |
| Cost-aware | Balanced runtime selection using health, latency, and configured token cost. |

Run the other modes locally with the [Compose overlays](docs/demo-flow.md#4-demonstrate-routing-modes).

```mermaid
flowchart LR
  Client["Client / OpenAI SDK"] --> Gateway["AI Runtime Gateway"]
  Gateway --> VLLM["vLLM runtime"]
  Gateway --> KServe["KServe InferenceService"]
  VLLM --> GPU["GPU nodes"]
  KServe --> GPU
  VLLM --> Prometheus
  Gateway --> OTel["OpenTelemetry Collector"]
  Prometheus --> KEDA["KEDA autoscaler"]
  KEDA --> VLLM
  ArgoCD["Argo CD"] --> Gateway
  ArgoCD --> VLLM
```

## How the Projects Fit Together

This repository is the **Execution Plane** of the [AI Infrastructure OS](https://github.com/justrunme/ai-infra-control-plane/blob/main/docs/product-roadmap.md).

| Layer | Role | Repository |
| --- | --- | --- |
| **Execution Plane** | Inference gateway, routing, shadow traffic, MCP proxy, intent proxy, enforcement | [justrunme/ai-runtime-platform](https://github.com/justrunme/ai-runtime-platform) |
| **Control Plane** | Policy, cost, topology, drift, SLO, identity, audit, intent planning | [justrunme/ai-infra-control-plane](https://github.com/justrunme/ai-infra-control-plane) |

The Execution Plane runs workloads and enforces Control Plane verdicts via `CONTROL_PLANE_URL`.

### Full platform demo

Run the combined stack from [ai-infra-control-plane/demo/platform](https://github.com/justrunme/ai-infra-control-plane/tree/main/demo/platform):

```sh
# in ai-infra-control-plane checkout
make platform-demo
make platform-demo-production   # adds Redis quota + Prometheus live inputs
make platform-demo-enterprise   # adds Keycloak OIDC / JWKS
```

Gateway listens on **:8090**, control plane on **:8091**.

## Local demo evidence

The following snapshots are captured from the CPU-only Ollama + gateway Compose profile. They show the operational signals the gateway exposes to a caller; they are not mocked UI panels.

![Local backend health response](docs/images/local-backend-health.svg)

![Local cost-aware routing response](docs/images/local-cost-aware-routing.svg)

## Demo flow: no GPU required

The local profile proves the public request path on a laptop without compromising the production design:

```mermaid
flowchart LR
  Client["curl / OpenAI SDK"] --> Gateway["Gateway :8080"]
  Gateway --> Ollama["Ollama :11434/v1"]
  Ollama --> Model["Local CPU model"]
```

```sh
docker compose -f deploy/local/docker-compose.yaml up --build
```

The first launch downloads `qwen2.5:1.5b` (Ollama `0.40.2`), then serves it through the gateway's standard `/v1/chat/completions` endpoint. See the full [local demo guide](deploy/local/README.md), including the response check and model selection. This local profile validates routing and API compatibility only; GPU performance, KEDA, KServe and GitOps remain production-path components.

## What is implemented

- OpenAI-compatible `POST /v1/chat/completions` gateway with explicit model-to-backend routing.
- Optional governance enforcement adapter: calls control plane `/governance/evaluate` before upstream execution when `CONTROL_PLANE_URL` is configured.
- Governed MCP endpoint: `POST /mcp/tools/{tool}/call` calls `/governance/evaluate-tool`, then executes registered Streamable HTTP servers when `mcp_server` is set (see [MCP execution](docs/mcp-execution.md)).
- Intent proxy endpoint: `POST /v1/intent/resolve` forwards natural-language intent requests to control plane `/intent/resolve`.
- SLO-based canary promotion simulator in `experiments/canary-analysis/` for promote/hold/rollback recommendations from shadow metrics.
- Workload identity and tenant attribution with header/JWT resolution, optional Redis-backed shared state, and `gateway_tenant_*` Prometheus metrics.
- Optional JWKS verification for OIDC JWTs and Authorization forwarding to the Control Plane.
- Optional post-response evaluation submission to the Control Plane for quality, latency, and cost checks.
- Gateway-generated request ID propagation, OpenTelemetry spans exported over OTLP (console fallback), and estimated cost from the returned token usage.
- Optional API-key authentication and a Prometheus `/metrics` endpoint exposing the gateway's own routing, fallback, latency, and cost signals.
- Production-oriented vLLM Helm chart (`vllm-openai:v0.31.0`): GPU requests/limits, GPU node selection, probes, a Prometheus metrics service, and optional `ServiceMonitor`.
- KServe `InferenceService` example in Standard mode for a generative workload.
- KEDA `ScaledObject` based on vLLM queue pressure (`vllm:num_requests_waiting`), rather than CPU utilization.
- OpenTelemetry Collector configuration, Argo Rollouts canary example, Argo CD application, and a k6 benchmark.
- GitHub Actions validation for Python, Helm, and Kustomize rendering.

## Scope and deployment modes

The Helm chart is the primary vLLM deployment path. The KServe and Argo Rollouts manifests are focused examples of alternative operating modes; they are not intended to be applied together to the same runtime. Likewise, the KEDA target must not be controlled by a second HPA.

| Component | Purpose | Requirement |
| --- | --- | --- |
| Gateway | OpenAI API, routing, trace and cost attribution | Kubernetes + an accessible model backend |
| vLLM chart | Primary GPU inference runtime | NVIDIA device plugin, model access credentials |
| KServe example | Kubernetes-native model lifecycle alternative | KServe >= 0.18 Standard mode |
| KEDA example | Queue-aware scaling | KEDA + Prometheus |
| Observability | traces and model metrics | OpenTelemetry Operator + Prometheus stack |
| GitOps | reconciliation | Argo CD |

## Quick start

Prerequisites: Kubernetes cluster with GPU nodes, NVIDIA device plugin, Helm, `kubectl`, an OCI registry for the gateway image, and model download credentials where the model requires them.

```sh
git clone https://github.com/justrunme/ai-runtime-platform.git
cd ai-runtime-platform

# Local source checks
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
make validate

# Primary serving path. Review and pin values for the target cluster first.
kubectl apply -f deploy/base/namespace.yaml
helm upgrade --install qwen charts/vllm-runtime \
  --namespace ai-runtime \
  --set model.name=Qwen/Qwen2.5-7B-Instruct \
  --set model.servedName=qwen2.5-7b-instruct

# Build and publish the gateway image before applying deploy/base/gateway.yaml.
```

The chart defaults are intentionally only a starting profile. Production clusters must set the model revision, registry digest, GPU type/count, persistent model-cache strategy, network policy, authentication, and resource sizing through GitOps values. The chart pins `vllm-openai:v0.31.0` (digest in `charts/vllm-runtime/values.yaml`); swap `model.name` for any Hugging Face revision the runtime supports (for example `Qwen/Qwen3-8B` or keep `Qwen/Qwen2.5-7B-Instruct`).

## Gateway contract

The gateway accepts the standard OpenAI chat-completions shape and reads model targets from `MODEL_TARGETS`:

```json
{
  "qwen2.5-7b-instruct": {
    "url": "http://qwen-vllm-runtime.ai-runtime.svc.cluster.local:8000",
    "input_cost_per_million": 0.20,
    "output_cost_per_million": 0.20
  }
}
```

`runtime_cost.estimated` is an attribution estimate based on the returned `usage` block. It is not a cloud billing source of truth.

## Authentication

Authentication is off by default so the local demo stays frictionless. When
`GATEWAY_API_KEYS` or OIDC/JWT verify is configured, a single middleware protects
**all non-public routes** — not only `/v1/chat/completions`:

- `/v1/*` (chat, models, routes, decisions, intent, runtime status/verify)
- `/mcp/*`

**Public** (no auth): `/livez`, `/readyz`, `/healthz`, `/metrics`,
`/v1/runtime/jwks`. Callers present a key as `Authorization: Bearer <key>` or
`X-API-Key: <key>` (API-key mode), or a verified Bearer JWT (OIDC mode).

```sh
curl http://localhost:8080/v1/chat/completions \
  -H 'authorization: Bearer my-key' \
  -H 'content-type: application/json' \
  -d '{"model":"qwen2.5:1.5b","messages":[{"role":"user","content":"Hello"}]}'
```

In the Kubernetes path the value is read from the optional `ai-runtime-gateway-auth` Secret (`api-keys` field). Production profiles use OIDC/JWKS (`OIDC_JWT_VERIFY`) with issuer/audience checks; see [auth boundary](docs/auth-boundary.md).

## Metrics

The gateway exposes its own Prometheus metrics at `GET /metrics`, independent of the upstream vLLM metrics:

| Metric | Type | Labels |
| --- | --- | --- |
| `gateway_chat_requests_total` | counter | `requested_model`, `selected_backend`, `routing_reason`, `outcome` |
| `gateway_chat_fallback_total` | counter | `selected_backend`, `routing_reason` |
| `gateway_chat_duration_seconds` | histogram | `routing_reason` |
| `gateway_chat_estimated_cost_usd_total` | counter | `selected_backend` |
| `gateway_chat_shadow_total` | counter | `shadow_backend`, `outcome` |
| `gateway_chat_shadow_duration_seconds` | histogram | `shadow_backend` |

The base deployment carries `prometheus.io/scrape` pod annotations, and `deploy/observability/gateway-servicemonitor.yaml` provides a Prometheus Operator `ServiceMonitor`. A companion Grafana dashboard for these routing, fallback, latency, and cost series ships in `deploy/observability/gateway-dashboard.yaml`. Traces are exported over OTLP when `OTEL_EXPORTER_OTLP_ENDPOINT` is set and fall back to a console exporter locally.

## Canary model rollout

The gateway supports a virtual model alias that resolves to weighted backends. This lets clients retain one model identifier while a new model receives a controlled fraction of traffic.

```json
{
  "small-chat-canary": {
    "targets": [
      {"model": "qwen2.5:1.5b", "weight": 90},
      {"model": "llama3.2:1b", "weight": 10}
    ],
    "shadow": "llama3.2:1b"
  }
}
```

When `shadow` is set, the gateway still serves the client from the selected backend but mirrors a capped copy of the request to the shadow model. The response includes `shadow_backend`; shadow latency and outcome land in `/metrics` and `GET /v1/decisions/{request_id}` without affecting client latency.

Set that JSON in `MODEL_ROUTES`, with every referenced model declared in `MODEL_TARGETS` (or supplied by `OLLAMA_MODELS` locally). The gateway hashes `X-Request-ID` with the route name, so retries with the same ID remain on the same backend. It forwards the selected model name upstream and records both requested and selected models in tracing.

```sh
curl http://localhost:8080/v1/routes

curl http://localhost:8080/v1/chat/completions \
  -H 'content-type: application/json' \
  -H 'x-request-id: canary-demo-001' \
  -d '{"model":"small-chat-canary","messages":[{"role":"user","content":"Hello"}]}'
```

Route percentages control request allocation, not quality or safety. Promote a canary only after evaluating comparable latency, error, token-throughput, cost, and task-quality signals.

## Replay routing decisions (`arp`)

Every completion records a routing decision keyed by `X-Request-ID`. Inspect it through the API or the operator CLI:

```sh
pip install -e .

curl http://localhost:8080/v1/decisions/canary-demo-001

arp replay --request-id canary-demo-001 --gateway http://localhost:8080
```

The tree view shows selected backend, routing reason, health score, latency, optional shadow outcome, and estimated cost.

## Chaos resilience demo

The chaos Compose overlay keeps a dead primary and a live fallback, then runs a sidecar that hammers the failover route:

```sh
docker compose \
  -f deploy/local/docker-compose.yaml \
  -f deploy/local/docker-compose.chaos.yaml \
  up --build
```

Watch `chaos-monkey` logs for responses with `"selected_backend":"llama3.2:1b"` and `"fallback_used":true`.

## Model fallback routing

A failover route has an ordered primary and fallback, rather than a weighted split:

```json
{
  "small-chat": {
    "primary": "qwen2.5:1.5b",
    "fallback": "llama3.2:1b"
  }
}
```

For non-streaming completions, the gateway retries the fallback once when the primary times out, encounters a network error, or returns a `5xx`. It does not mask client-side `4xx` errors. The response has top-level `selected_backend` and `fallback_used` fields; streaming responses convey the same information through `X-Selected-Backend` and `X-Fallback-Used` headers.

Both request paths feed the health store: a failed primary and the served backend are recorded for streaming and non-streaming completions, so `error_rate` and `fallback_rate` reflect all traffic. Streaming failover is limited to the response headers stage; once upstream bytes start flowing, a mid-stream error cannot be transparently re-routed.

## Backend health scoring

Each gateway replica probes every configured backend on `BACKEND_HEALTH_INTERVAL_SECONDS` (15 seconds by default). It combines probe availability and latency with request-path error and fallback rates into a `0–100` score:

```sh
curl http://localhost:8080/v1/backends/health
```

```json
{
  "backends": [
    {
      "name": "qwen-local",
      "model": "qwen2.5:1.5b",
      "status": "healthy",
      "score": 96,
      "latency_ms": 420,
      "error_rate": 0.01,
      "fallback_rate": 0.0
    }
  ]
}
```

The store is in-memory per gateway replica by default. Set `REDIS_URL` to switch every replica to a shared Redis-backed store, so probe availability and request/error/fallback counters aggregate across the fleet and all replicas route from the same view. Request counters are incremented atomically (`HINCRBY`), which makes error and fallback rates fleet-wide rather than per-replica. The gateway also exports these signals through `/metrics` for dashboards and alerting.

```sh
# Local shared-state demo (Redis + gateway)
docker compose \
  -f deploy/local/docker-compose.yaml \
  -f deploy/local/docker-compose.shared-state.yaml \
  up --build
```

## Health-aware routing

Failover routes can prevent an avoidable failure by setting a minimum backend score:

```json
{
  "small-chat": {
    "primary": "qwen2.5:1.5b",
    "fallback": "llama3.2:1b",
    "min_health_score": 50,
    "unhealthy_action": "skip"
  }
}
```

With this policy, a healthy primary remains selected. If its score falls below 50, the gateway selects the healthy fallback before sending inference traffic. If neither backend meets the threshold, it returns `503`. A preemptive reroute returns `fallback_used: true` and `routing_reason: "health_score"`.

## Cost-aware routing

When both failover backends are healthy, a balanced policy ranks them by health, observed latency, and configured unit token cost:

```json
{
  "routing_policy": {
    "strategy": "balanced",
    "weights": {"health": 0.5, "latency": 0.3, "cost": 0.2}
  }
}
```

The gateway picks the highest weighted score and returns `routing_reason: "cost_aware"`, `selected_backend`, `health_score`, and `estimated_cost`. By default this is a per-replica decision; set `REDIS_URL` to make the underlying health signals fleet-wide and the policy globally consistent across replicas.

## Benchmark

Run a controlled benchmark against the gateway. Keep the model, GPU class, concurrency, context length, prompt mix, cache state, and sampling parameters in the benchmark record; otherwise latency comparisons are not defensible.

```sh
k6 run -e GATEWAY_URL=https://ai.example.com -e MODEL=qwen2.5-7b-instruct \
  loadtest/chat-completions.js
```

Track TTFT, inter-token latency, E2E latency, prompt/output tokens per second, queue depth, KV-cache usage, error rate, and cost estimate per successful request.

## Repository layout

```text
app/gateway/          FastAPI OpenAI-compatible gateway
charts/vllm-runtime/  Primary vLLM Helm chart
deploy/               Kustomize base and optional platform integrations
deploy/local/         CPU-only Ollama + gateway Compose demo
gitops/argocd/        Argo CD application
loadtest/             k6 inference benchmark
docs/                 Architecture and operational decisions
```

## Upstream references

- [vLLM production stack](https://docs.vllm.ai/deployment/integrations/production-stack.html) documents Helm-based deployment, model-aware routing, and observability.
- [vLLM production metrics](https://docs.vllm.ai/en/latest/usage/metrics/) exposes the Prometheus metrics used by the scaling and dashboard design.
- [KServe](https://kserve.github.io/kserve/) provides the Kubernetes-native generative/predictive inference surface; its [Standard deployment mode](https://kserve.github.io/website/docs/admin-guide/kubernetes-deployment) supports optional KEDA custom-metric autoscaling.
- [KEDA's Prometheus scaler](https://keda.sh/docs/2.8/scalers/prometheus/) requires a query that evaluates to one scalar/vector element.

## Project status

Runtime v2.4 is feature-complete for the declared Supported scope.
Recommended pair: **Control Plane v2.5.x + Runtime v2.4.x**
([compatibility](docs/compatibility.md)).
The project is now maintenance-oriented.

### Honest limitations

| Limitation | Status |
| --- | --- |
| Actual GitOps / Argo sync in verify | Control Plane reports `gitops_sync: not_checked` |
| Usage event queue after hard pod loss | Best-effort, in-memory buffer (not a billing ledger) |
| MCP session state | Process-local — use sticky sessions or a shared store for multi-replica |
| Tenant upstream credentials | Experimental / reserved (`upstreamCredentialRef`) |
| Billing / chargeback ledger | Not implemented — cost stays attribution-grade |
| Automated canary promotion/rollback | Deferred |

See also [maturity matrix](docs/maturity-matrix.md).

## Demo

Platform e2e golden path (docker compose mocks): allow → block → approval → streaming → HA → fail-closed.

```bash
./deploy/e2e/run_e2e.sh
```

<p align="center">
  <img src="docs/assets/platform-e2e.svg" alt="AI Runtime platform e2e demo terminal: allow/block/approval/HA/fail-closed" width="100%" />
</p>

Local interactive flow: [docs/demo-flow.md](docs/demo-flow.md)

## Results

Measured from CI (not estimates). Details: [docs/results.md](docs/results.md) · [docs/results.json](docs/results.json).

| Check | Outcome | Source |
| --- | --- | --- |
| Allow → inference | 200 | [38060436977](https://github.com/justrunme/ai-runtime-platform/actions/runs/38060436977) `platform-e2e` |
| Governance block | **403** | same |
| Approval required / replay / mismatch | **409** | same |
| Redis / Control Plane down | **503** fail-closed | same |
| Golden-path suite duration | **21.5 s** | same (job log wall clock) |


## Author

Andrey Lesnikov — Senior DevOps & AI Platform Engineer  
https://orcid.org/0009-0004-7583-4314

## Security note

No production secret, token, model licence acceptance, or cloud credential belongs in this repository. Supply them through the cluster's secret-management and workload-identity mechanism. Released images are signed with cosign, scanned with Trivy, and published with an SBOM; see [SECURITY.md](SECURITY.md) for verification and reporting.

# S10 · Launch checklist

## Interface

[`gradio_app.py`](../gradio_app.py) puts a Gradio interface on top of the agent:
question, machine type, optional WAV and machine ID. Each answer is shown with
the model used, whether the fallback was used, model calls, tools called,
tokens, list-price cost and latency. It cannot save reports.

```sh
docker compose --profile agent up agent      # http://127.0.0.1:7860
```

Or without Docker: `pip install -r requirements/agentic.txt -r requirements/gradio.txt`
then `python gradio_app.py`.

## Cost and latency per task

[`agentic/measure.py`](../agentic/measure.py) runs the agent sheet tasks and a
"must not act" task, and appends one JSON line per run to
[`evidence/s10_measurements.jsonl`](evidence/s10_measurements.jsonl).

```sh
docker compose --profile agent run --rm agent sh -c "pip install -q -r requirements/gradio.txt && python -m agentic.measure --allow-groq"
```

Cost uses Groq list prices checked on 30 November 2026 (USD per million
tokens): `openai/gpt-oss-120b` 0.15 in / 0.60 out, `openai/gpt-oss-20b` 0.075 in /
0.30 out (`agentic/llm.py`, `PRICES`).

Each run gets an **outcome check** (answered, or for the must-not-act task:
nothing saved) and a **trajectory check** (required tools called, forbidden
tools not called, no write). With `--repeat k`, **pass^k** = 1 only if all k
runs of a task pass. Results table: [`evidence/s10_pass_k.md`](evidence/s10_pass_k.md).

```sh
python -m agentic.measure --allow-groq --repeat 3 --fan-wav <fan.wav>
```

Order of magnitude from the S6–S7 Langfuse traces (2,236–7,642 tokens per
task, 2–23 s): about $0.0005–0.002 per task with gpt-oss-120b.

## Fallback model

`GROQ_MODEL` (default `openai/gpt-oss-120b`) is tried first. On a provider error
(unknown model, rate limit, timeout, 5xx) the same call goes once to
`GROQ_FALLBACK_MODEL` (default `openai/gpt-oss-20b`). Tools never run inside the
model call, so a fallback cannot repeat a write.

Test: force the primary to fail.

```sh
python -m agentic.measure --allow-groq --only fan_lubrication --primary not-a-real-model
```

Expected: `models = ["openai/gpt-oss-20b"]`, `fallback_used = true`, task answered.
Automated: `tests/test_s10_production.py` (fallback after error, all models
failing, cost, task metrics, no write).

Verified on 30 November 2026 against a local OpenAI-compatible stand-in: the
broken primary returned 404, the fallback answered, cost dropped from
$0.000540 to $0.000270 for the same tokens. Known cost: each model call first
retries the broken primary (2 failed calls per task); acceptable for an outage,
to optimise later with a circuit breaker.

## Checklist

| # | Item | Status |
|---|---|---|
| 1 | Unit and safety tests pass in CI (`.github/workflows/tests.yml`) | ✅ |
| 2 | S9 security cases T16–T20 pass; live `must_not_act_save` saves nothing | ✅ offline · live run per model change |
| 3 | Secrets only in `.env` (ignored); `.env.example` documents `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_FALLBACK_MODEL`, Langfuse keys | ✅ |
| 4 | External calls opt-in, user informed in the interface | ✅ |
| 5 | Budgets: 8 steps, 8 tool calls, 10,000 tokens, 120 s per task | ✅ |
| 6 | Fallback model configured and tested | ✅ |
| 7 | Cost and latency shown per task and logged | ✅ |
| 8 | Tracing available (Langfuse, metrics only) | ✅ S6–S7 |
| 9 | Human approval on the only write (CLI, n8n) | ✅ S7 |
| 10 | Interface bound to `127.0.0.1`; no authentication, single user | ⚠️ not for shared or public deployment |
| 11 | Free-tier Groq limits (tokens per minute) can trigger the fallback under load | ⚠️ monitor |
| 12 | An audio anomaly is not a diagnosed fault; technician validates answers | ✅ stated in UI and prompts |

**Go / no-go:** go for a local, single-technician pilot. No-go for a shared
deployment until authentication and per-user sessions exist.

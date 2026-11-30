# S7 · n8n workflow with human approval

[`machineear_report_approval.json`](machineear_report_approval.json) is an
exported n8n workflow. It runs one MachineEar step through the existing web API
and puts a human approval gate in front of the write.

```text
Form: analysis ID, reviewer, language
  -> READ  GET  /api/analyses/{id}            (no side effect)
  -> found? ── no ──> "Analysis not found. Nothing was written."
  -> Human approval form (shows equipment, score, threshold, decision)
  -> approved AND applicability checked? ── no ──> "Cancelled. Nothing was written."
  -> WRITE POST /api/analyses/{id}/report     (LLM call, overwrites the stored report)
  -> completion page with reviewer and time
```

| Node | Access | Why |
|---|---|---|
| `READ - Get analysis` | Read | Loads the stored audio result so the reviewer sees what will be sent. |
| `Human approval` | Human | n8n form page. The reviewer must pick *Approve* **and** confirm the machine type/ID. |
| `WRITE - Regenerate report` | Write | Sends the analysis and cited passages to the configured LLM provider and replaces the saved report. Runs only after approval. |

## Run it

1. Start the MachineEar backend (`docker compose up` or
   `python -m uvicorn backend.main:app --port 8000`) with `GROQ_API_KEY` in `.env`.
2. In n8n: **Workflows → Import from file** and choose the JSON.
3. Open the `Config and inputs` node and set `api_url`:
   - n8n in Docker on the same computer: `http://host.docker.internal:8000` (default);
   - n8n installed with npm/desktop: `http://127.0.0.1:8000`;
   - n8n Cloud: n8n's servers cannot reach your laptop. Expose the backend with a
     tunnel (for example `ngrok http 8000`) and paste the HTTPS URL. The backend has
     no authentication, so stop the tunnel after the demo.
4. Activate the workflow and open the production form URL
   (`/form/machineear-report`), or use **Test workflow**.
5. Enter an analysis ID from the MachineEar history.

## Verified run

Tested on 30 November 2026 with n8n 1.123 and the real `backend/main.py`. A local
stand-in replaced the Groq API, and the analysis was a synthetic record, not a
recording.

| Path | Result | LLM calls | Stored report |
|---|---|---|---|
| Approve + applicability confirmed | HTTP 200, completion page shows reviewer and time | 1 | Replaced |
| Approve, applicability **not** confirmed | "Cancelled. Nothing was written." | 0 | Unchanged |
| Reject | "Cancelled. Nothing was written." | 0 | Unchanged |
| Unknown ID | "Analysis not found (HTTP 404)" | 0 | — |

The approval is a form choice by whoever opens the form. It is not
authenticated, so protect the n8n form (n8n form authentication or a private
instance) before real use. The regenerated report remains a draft for technician
review; an audio anomaly is not a diagnosed fault.

## Screenshots of the live run

Workflow in n8n:

![n8n workflow](n8n_flow.png)

Executions tab: the approved run goes through WRITE; the rejected run ends on
"End - rejected" and WRITE is never executed.

![Approved run](demo_approved.png)
![Rejected run](demo_rejected.png)

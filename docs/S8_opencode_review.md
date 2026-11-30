# S8 · OpenCode change and human review

[`AGENTS.md`](../AGENTS.md) gives coding agents the project map, commands,
frozen files, tool access rules and the checks to run before finishing.

Agent: OpenCode 1.19.6, Build mode, Gemini 3.5 Flash Lite.
Reviewer: Bally-Stone MOUDIANGO, 30 November 2026.

## Request given to OpenCode

```text
Add a unittest module tests/test_n8n_workflow.py that loads
n8n/machineear_report_approval.json without starting n8n and checks:
1. the only node that sends a POST request is "WRITE - Regenerate report";
2. it is reachable only from output 0 (true branch) of the "Approved?" IF node;
3. "Approved?" requires both the Decision to start with "Approve" and
   "Applicability checked" to start with "Yes" (combinator "and");
4. the rejected and not-found branches end on completion nodes and never
   reach the WRITE node.
Follow AGENTS.md: standard unittest, no network, list the test in
docs/code/README.md, run the full suite and report the result.
```

## Review

To check that the tests really protect the approval, the workflow JSON was
broken on purpose five times (each change reverted afterwards).

| Deliberate break in the workflow | First version | After the requested fix |
|---|---|---|
| WRITE connected to the false branch of `Approved?` | Detected | Detected |
| `and` changed to `or` in `Approved?` | Detected | Detected |
| WRITE connected directly after `Analysis found?` (no approval) | Detected | Detected |
| False branch of `Approved?` disconnected (no "Cancelled" page) | **Missed** | Detected |
| Not-found branch sent to `Human approval` | **Missed** | Detected |

| Check | Result |
|---|---|
| Only `tests/test_n8n_workflow.py` and `docs/code/README.md` changed | Yes |
| No frozen file, secret, WAV or generated analysis in `git diff` | Yes |
| Test fails if WRITE is on the false branch | Yes |
| Test fails if `and` becomes `or` | Yes |
| Full suite with all dependencies | 76 tests, 14 skipped, 0 failed. On a laptop without `langgraph`, `mcp`, `langdetect` and `fastapi`, unrelated modules fail at import; the 4 new tests pass. |
| Changes requested to OpenCode before accepting | Test 4 was vacuous: it started from the end nodes, which have no outgoing connections, so it could never fail. Requested to start from the false outputs of `Approved?` and `Analysis found?`. OpenCode fixed it. Lines 103-104 still check from the end nodes; harmless and kept. |
| Decision | **Accepted** after one requested change |

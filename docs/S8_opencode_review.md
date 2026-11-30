# S8 · OpenCode change and human review

[`AGENTS.md`](../AGENTS.md) gives coding agents the project map, commands,
frozen files, tool access rules and the checks to run before finishing.

## Request given to OpenCode

Run from the repository root, after `opencode` has loaded `AGENTS.md`:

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

## Review before accepting

| Check | Result |
|---|---|
| Only `tests/test_n8n_workflow.py` and `docs/code/README.md` changed | _to fill_ |
| No frozen file, secret, WAV or generated analysis in `git diff` | _to fill_ |
| The test fails if the WRITE node is connected to the false branch (checked by editing the JSON temporarily) | _to fill_ |
| The test fails if the `and` becomes `or` | _to fill_ |
| Full suite: passed / skipped / failed | _to fill_ |
| Changes requested to OpenCode before accepting | _to fill_ |
| Decision | _accepted / rejected_ |

Commit the accepted change as `S8: OpenCode n8n approval test (reviewed)`.

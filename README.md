# MachineEar: connecting machine sounds to maintenance manuals

MachineEar brings together two parts of our project: detecting unusual machine
sounds and finding useful information in maintenance manuals. The idea is to
give a technician both the audio result and relevant source passages to review,
with a clear reference to the document and page each passage came from.

This branch builds on **Ballystone's audio anomaly-detection work**. His acoustic
extraction, training, final model (`logmel_knn5_mean`) and saved evaluation remain
unchanged. Our contribution here is the document-retrieval side and its connection
to that existing predictor. We have not retrained his models or changed their
thresholds.

## Project capabilities

- **Audio analysis** uses the existing fan and pump models and returns a score,
  frozen threshold and per-window results for a WAV recording.
- **Manual retrieval** searches local fan and pump documentation and returns
  verified passages with physical PDF page citations.
- **Connected analysis** combines an audio result with manual evidence for a
  technician to review.
- **Agent tools** provide validated audio analysis, manual search and approved
  report revision saving. A bounded LangGraph agent can choose among them.
- **MCP** exposes manual search over a local stdio server.
- **Interfaces** include a web frontend and backend, plus a Streamlit interface.
  See the [interface guide](docs/interface_guide.md) for feature-specific setup.
- **Tracing** optionally records operational metrics with Langfuse; see
  [TRACES.md](TRACES.md) for the five traced requests.
- **n8n** runs report regeneration behind a human approval form.

An unusual sound is an anomaly indication. A technician must review
observations, manual applicability and maintenance decisions.

## How retrieval works

The retrieval part of RAG, or retrieval-augmented generation, is implemented.
It can find and return source passages. The repository also contains a web interface and report-generation features described in the [interface guide](docs/interface_guide.md).

### 1. Extracting the manuals while keeping their sources

We processed **12 fan and pump PDFs containing 835 physical pages**. We used
**PyMuPDF** to extract native text and local **MuPDF/Tesseract OCR** where a page
contained scanned text. The scanned maintenance guide needed a column-aware OCR
profile to preserve its reading order.

Each page keeps its original PDF filename, physical page number, any printed
page label, text blocks and coordinates. SHA-256 checksums record which source
PDF and page text were used. Original PDFs are preserved, and OCR copies are
saved separately. You can browse the extraction in
[the document index](results/rag/extraction/index.html).

OCR still needs human proofreading. Unreviewed OCR, blank pages and other pages
flagged for review are excluded from default retrieval. The current index uses
**828 eligible pages**.

### 2. Splitting pages into passages

We created **3,353 chunks**, each copied exactly from a single page. Every chunk
keeps its source page, character offsets and citation, so a returned passage can
be checked against the extracted text.

Chunks are limited to 480 model tokens, including the embedding prefix, and
350 words, with up to 40 words of overlap. This gives search some surrounding
context while staying within the model's input limit. Python handles the
chunking, **Hugging Face tokenizers** counts tokens, and **langdetect** provides
language hints. Those hints are heuristic, so an explicit language is useful
for short questions.

### 3. Building local semantic and keyword search

We use the quantized **Xenova/multilingual-e5-small** embedding model to represent
passages and questions as 384-dimensional vectors. This supports multilingual
semantic search, including our English and French examples. The model runs
locally through a **Node.js ONNX Runtime** worker, using the `query:` and
`passage:` prefixes expected by E5.

The vectors are stored in a **NumPy** file and searched using cosine similarity.
Alongside them, **SQLite FTS5 with BM25** provides keyword search for terms such
as grease grades, bearing names and maintenance instructions. Python combines
the two rankings using **reciprocal rank fusion**. This is our hybrid search;
it does not require a separate vector-database service.

### 4. Filtering results and verifying citations

Search considers the selected machine family and language. Before a passage is
returned, the pipeline checks its exact text and offsets, citation metadata and
the original PDF checksum. It also checks the index and tokenizer fingerprints
to reject stale or mismatched assets.

Results include the source document, physical PDF page and passage text. If
there are no supported passages, the response says so. A similarity score is
not a confidence probability, and a generic manual is not automatically
applicable to a particular manufacturer or machine model.

### 5. Connecting retrieval to Ballystone's audio result

`audio_bridge.py` calls Ballystone's original `scripts/predict_audio.py` and
adapts its JSON output for `analyze_recording()`. It passes through his scores,
thresholds and window results; it does not implement another detector.

The connected pipeline uses the machine family, the anomaly flag and optional
technician notes to form a maintenance query. The flag changes the general
inspection intent, but it does not infer a specific fault. Raw scores and dataset
IDs are not used as manual-search terms.

### Tools used

| Part | Tools |
| --- | --- |
| PDF text and page layout | PyMuPDF |
| Scanned-page OCR | MuPDF's integrated Tesseract; Pillow for image handling |
| Chunking and language hints | Python, Hugging Face tokenizers, langdetect |
| Semantic embeddings | Quantized Xenova/multilingual-e5-small |
| Local embedding inference | Node.js and onnxruntime-node |
| Vector storage and similarity | NumPy and cosine similarity |
| Keyword search | SQLite FTS5 and BM25 |
| Combining search results | Reciprocal rank fusion in Python |
| Source verification | SHA-256, page metadata and exact-text/offset checks |
| Software checks | Python unittest |

## Set it up on another laptop

Clone this branch and run commands from the repository root. Install Node.js
and npm separately, then create and activate a Python environment. In Windows
PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements/rag.txt
python -m machineear.rag.local_embeddings --prepare
```

On Linux/macOS, replace the activation command with `source .venv/bin/activate`.
See [setup](docs/setup.md) for the Windows/Python 3.15 installation note and
other environment details.

The preparation command downloads the pinned local embedding model, tokenizer
and ONNX runtime. The manuals, extracted pages, chunks and prepared index are
already in the repository, so you do not need to extract or embed them again.
PDF processing and search run locally; document contents and queries are not
sent to an external embedding or LLM service. Leave `MACHINEEAR_RESOURCE_ROOT`
unset to use the cloned assets.

You can try document search without providing any recording:

```sh
python -m machineear.rag.retrieve_documents search --machine-type fan --language en --query "What NLGI grease grade is specified for fan bearings?"
```

## Try the full pipeline with one WAV file

**You can analyze a single WAV file without downloading the original recording
dataset.** After setup, place your file in the repository folder or provide its
full path. Use a recording of at least two seconds and choose the correct
machine family and trained machine ID.

```sh
python -m machineear.analyze_recording --wav "my_recording.wav" --machine-type fan --machine-id id_00 --notes "Which bearing lubrication checks are documented?" --output results/analysis/my_recording.json
```

Replace `my_recording.wav` with your filename. For a pump, use `--machine-type
pump`. Supported IDs are `id_00`, `id_02`, `id_04` and `id_06`; select the bundle
that corresponds to the machine being recorded. The program does not identify
the equipment automatically. Notes are optional; the example is a question,
not an observation of a bearing fault. Use `--language fr` for French retrieval.

The command prints the structured result and saves it to
`results/analysis/my_recording.json`. It contains:

- Ballystone's anomaly score, saved threshold, anomaly flag and window results.
- The technician context and the query used for retrieval.
- Relevant manual passages with their document and physical-page citations.
- Retrieval status and timing information.

An anomaly means the sound is unusual according to the selected model; it does
not confirm a mechanical fault. If retrieval is unavailable, the result keeps
the audio prediction and reports `audio_only` with an error. The JSON is an
analysis result, not an LLM-generated maintenance report.

## Repository layout

```text
machineear/
    rag/                   PDF extraction, chunks, embeddings, search and evaluation
    analyze_recording.py   Connect audio predictions to cited retrieval
    audio_bridge.py        Call Ballystone's original predictor
    paths.py, runtime.py   Resource paths and native runtime setup
    agent_tools/           Validated read and approved-write tool contracts
agentic/                   LangGraph loop, CLI and MCP client
server.py                  Local read-only MCP manual-search server
backend/, frontend/        Web API, web interface and speech support
streamlit_app.py           Streamlit interface
schemas/                   Exported tool schemas
notebooks/                 Project and session notebooks
scripts/                   Ballystone's original audio scripts
data/manuals/              Original fan and pump PDFs
data/features/             Original combined feature CSV
results/rag/               Extracted text, chunks, vectors, SQLite index and checks
results/logmel_knn/         Existing frozen audio models
results/final_test/         The audio team's saved evaluation
tests/                     RAG, connector and citation tests
docs/                      Setup, methods, evaluation and code reference
```

The feature CSV is included as reference data; RAG does not use its acoustic
values or labels as document evidence. The fixed split remains at
`results/baseline/data_splits.csv`. Recordings, virtual environments, downloaded
embedding weights, secrets and individual recording analyses are excluded from Git.

## Checks and current limits

Our saved retrieval development checks found the declared reference page in the
top five results for **12 of 15 technical questions**. Two unrelated questions
returned no passages at the revised cutoff, giving **14 of 17 development checks**
overall. All 75 returned passages matched text re-extracted from the original
PDFs. The cutoff was tuned on these examples, so these are development findings,
not an independent retrieval-accuracy estimate.

Run the suite with:

```sh
python -B -m unittest discover -s tests -v
```

In a local Windows run with the embedding runtime, 72 tests ran successfully,
with five skipped because of missing normal-training recordings, OCR data or UI
dependencies. The audio team's
final-test results are recorded separately in [evaluation](docs/evaluation.md);
this RAG work did not retrain the model, change thresholds or rerun that test.

## Agent, MCP and tracing

Install the optional agent dependencies in the environment set up above.

```powershell
python -m pip install -r requirements/agentic.txt
python -m agentic.mcp_client
python -m agentic.mcp_client --query "fan bearing lubrication" --machine-type fan
```

The first MCP command lists the available tool. The second performs a local
manual query and requires the prepared embedding runtime. The executed
[Session 3 notebook](notebooks/MachineEar_S3_MCP.ipynb) demonstrates the call.

The [agent sheet](docs/agent_sheet.md) lists five project requests. Its three
tools and Pydantic contracts are described in
[the exported schemas](schemas/machineear_tools.json). Saving a report revision
requires technician approval of the exact text through the local host.

The agent CLI uses Groq only with explicit opt-in. Configure `GROQ_API_KEY` in
your environment before running it:

```powershell
python -m agentic.run --allow-groq "Find fan bearing lubrication instructions with sources."
```

The request, tool definitions and observations, including returned manual
passages, are sent to Groq when this flag is used. The CLI loads the repository
`.env` when tracing is enabled. For Langfuse setup, use
`python -m pip install -r requirements/tracing.txt` and follow
[TRACES.md](TRACES.md). Tracing is opt-in and records operational metrics.
TRACES.md lists the five live traces and the fix found in one of them.

### n8n workflow (S7)

[`n8n/machineear_report_approval.json`](n8n/machineear_report_approval.json)
reads an analysis through the web API, shows it on an n8n approval form and
regenerates the stored report only after a technician approves it and confirms
the equipment. See [n8n/README.md](n8n/README.md) to import and run it.

### Evaluation, safety and production (S9, S10)

[docs/S9_safety_plan.md](docs/S9_safety_plan.md) describes the 20 test cases
(`python -B -m unittest tests.test_s9_evaluation -v`) and maps two OWASP agentic
risks to their controls. [docs/S10_launch_checklist.md](docs/S10_launch_checklist.md)
covers the Gradio interface (`gradio_app.py`), cost and latency per task
(`python -m agentic.measure --allow-groq`) and the fallback model.

Coding agents follow [AGENTS.md](AGENTS.md); the reviewed OpenCode change is
recorded in [docs/S8_opencode_review.md](docs/S8_opencode_review.md).

## Web interface

Install the web requirements alongside the audio and RAG dependencies:

```powershell
python -m pip install -r requirements-web.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. The interface can use Groq for generated chat and
reports when configured. Consult the [interface guide](docs/interface_guide.md)
for voice, report and environment details. Review generated content and source
applicability before use.

- [Setup and commands](docs/setup.md)
- [Architecture](docs/architecture.md)
- [Evaluation and limitations](docs/evaluation.md)
- [Code and API reference](docs/code/README.md)
- [Data sources and PDF licences](docs/data_sources.md)

- [Web interface and report evaluation guide](docs/interface_guide.md)

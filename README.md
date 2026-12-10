# litreview-agent

A local-first assistant for literature discovery, AI-assisted title/abstract screening, human review, open-access PDF retrieval, structured evidence extraction, cross-paper synthesis, and Markdown reporting.

**Current baseline:** Stage 10, package version `1.0.0`, branch `stage10`. The CLI and Streamlit workflows include structured evidence extraction, quote verification, cross-paper synthesis, human finding review, and Markdown state-of-the-art reporting. Automated validation includes offline tests, GitHub Actions, and opt-in live API tests.

> **Development security warning:** HTTP logs and some error messages can expose API keys, contact emails, and signed download tokens. Credential protection is incomplete; two security regression cases remain expected failures, with remediation deferred until after Stage 10. Do not share raw logs, commit `.env`, or treat this baseline as security-hardened.

## Documentation

Detailed experiments, implementation history, unresolved questions, and deferred improvements are kept outside this quick start:

| Document | Contents |
| --- | --- |
| [Stages 1-6](docs/validation/stages1-6.md) | Notebook-to-CLI development, SQLite, Crossref, screening criteria, human review, and Groq/Ollama integration; historical confirmations remain to review. |
| [Stage 7](docs/validation/stage7.md) | Streamlit and bibliographic-export validation, Zotero checks, metadata limitations, and pending confirmations. |
| [Stage 8](docs/validation/stage8.md) | PDF retrieval, `not_found` investigations, text-quality and fontTools checks, Streamlit validation, security follow-up, and the DEI environment. |
| [Stage 9](docs/validation/stage9.md) | Evidence extraction, quote verification, synthesis, human finding review, Windows/Bengio test results, and pending scientific validation. |
| [Stage 10](docs/validation/stage10.md) | Markdown reporting, report accuracy and evidence traceability, automated and live API validation, and remaining limitations. |

These are validation records, not claims of general screening accuracy or exhaustive literature coverage. Their confirmation registers remain open for later review.

## Installation and configuration

**Requirements:** Python **3.11 or newer** and an isolated virtual environment. Stage 10 was tested with Python **3.13.12** on the personal Windows PC and **3.13.2** on the DEI Linux machine (Bengio). Ollama is needed only when selecting local LLM inference; Groq is the hosted alternative. Full-text retrieval itself does not require an LLM.

Run from the repository root. The examples below use Python 3.13 and do not replace a system Python installation.

### Windows / PowerShell

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[web,dev]"
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

### Linux / bash

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[web,dev]"
[ -f .env ] || cp .env.example .env
chmod 600 .env
```

On Bengio, the personal interpreter is available as `~/.local/bin/python3.13`; use that path instead of `python3.13` when it is not on `PATH`. Keep installations project-local and do not modify shared Python or Ollama installations. The environment setup is recorded in the [Stage 8 validation](docs/validation/stage8.md#22-development-environment).

### Configure `.env`

Edit `.env` in your editor, using [.env.example](.env.example) as the template. Existing environment variables take precedence over `.env` values.

| Purpose | Settings |
| --- | --- |
| OpenAlex | Fill in `OPENALEX_API_KEY` locally. |
| Scholarly API contact | Set `CONTACT_EMAIL`; it is used for Crossref polite access and the Unpaywall fallback. |
| Local Ollama | Set `LLM_PROVIDER=ollama`, `OLLAMA_BASE_URL=http://localhost:11434/v1`, and `OLLAMA_MODEL=llama3.1:8b`. Ollama must be running with the selected model installed. |
| Hosted Groq | Set `LLM_PROVIDER=groq`, fill in `GROQ_API_KEY`, and select `GROQ_MODEL` (the recorded default is `openai/gpt-oss-20b`). |
| Storage | Defaults: `LITAGENT_DATA_DIR=data` and SQLite at `data/literature.db`. `LITAGENT_DB_PATH` can override the database location. |

Timeout, retry, and structured-output settings are also available in the template. A Groq key is not required when using Ollama. Local Ollama inference does not make discovery/download requests offline: those still contact external services.

## Web interface

With the virtual environment active:

```bash
python -m streamlit run app/streamlit_app.py --server.address localhost
```

Open `http://localhost:8501` on the computer running Streamlit. Keep the process running while using the app; stop it with `Ctrl+C`.

Create or select a project, configure its criteria, then use **Search**, **Screening**, **Review**, **Full text**, **Evidence & synthesis**, **Export**, and **Log**. Model suggestions and human decisions are stored separately. Groq sends model inputs to an external service; an Ollama endpoint on another machine is also treated as external.

## Basic CLI workflow

The following is an illustrative small trial, not the saved criteria of the historical `ui_test` project. Replace the topic and criteria with your review protocol.

```bash
litagent project create demo --topic "human-in-the-loop machine learning"
litagent project criteria demo --include "empirical study with an evaluation" --exclude "editorial, opinion piece or book review"
litagent search "human-in-the-loop machine learning" --project demo --source openalex --source crossref --limit 10
litagent screen --project demo --max 10
litagent papers --project demo
```

Review the records in Streamlit or use `litagent review --help` for the CLI syntax. The `--paper` argument requires a numeric ID from `litagent papers`; decisions and notes must reflect the review actually performed. Once human reviews exist:

```bash
litagent evaluate --project demo
litagent export --project demo --format bibtex --subset human_include --out data/included.bib
litagent status --project demo
```

`export` also supports `csv`, `json`, and `searches`. Bibliographic subsets are `human_include` (default), `model_include_unreviewed`, and `all`; search-history exports describe project search runs rather than a filtered bibliography.

**Interpretation:** `--limit` is per search source, not a project-size target. `--max` caps the records processed by screening, not the number of LLM requests. A record without an abstract is `skipped` / `uncertain` and is not sent to the model; `ok` means processing succeeded, not necessarily `include`. Evaluation compares human reviews only with eligible successful model screenings, so `compared` can be smaller than the number reviewed.

Changing criteria creates a new screening fingerprint while preserving history. To deliberately re-screen the same criteria, for example when comparing providers, use `--redo` with the appropriate `--provider` and `--model`; changing provider alone does not force re-screening.

For older JSON datasets, use `litagent import-json --help`. Direct `litagent screen FILE.json` and `screen --topic` examples from earlier stages are not part of the current workflow. Historical behavior and import-format limitations remain documented in [Stages 1-6](docs/validation/stages1-6.md).

## Full-text retrieval

After selecting papers through human review:

```bash
litagent fulltext --project demo
litagent fulltext-status --project demo
```

The default subset is `human_include`. Choose a broader set explicitly with `--subset`:

| Value | Papers considered |
| --- | --- |
| `human_include` | Papers included by a human reviewer. |
| `include_any` | Human-included papers plus unreviewed papers suggested as `include` by the model. |
| `all` | All papers in the project, without changing their review decisions. |

The pipeline uses OpenAlex and, when configured, Unpaywall to locate reported OA copies, downloads available PDFs to `data/fulltext/` by default, and stores page text and asset metadata in SQLite. Successful parsed results are reused. `fulltext-status` displays stored outcomes; it does not perform retrieval.

`not_found` means that the current locator returned no source-reported OA location for the identifier, not that the paper does not exist or that institutional access is unavailable. `open_access` does not guarantee download success. `parsed` does not guarantee error-free text on every page. See [status semantics](docs/validation/stage8.md#32-location-lookup-and-status-semantics).

**Retry commands address different operations:**

```bash
litagent failures --project demo
litagent screen --project demo --retry-failed
litagent fulltext --project demo --retry-failed
```

The first two concern model screening, not failed searches or PDF downloads. Search failures remain in search history. Full-text retry may reuse the stored PDF URL and does not guarantee discovery of an alternative copy; the exact behavior and validation limits are recorded in [Stage 8](docs/validation/stage8.md#34-retry-behavior).

In Streamlit, the **Full text** subset selector controls retrieval only. Its results table and built-in CSV export include all stored full-text records for the project. This is separate from the filtered bibliographic exports in the **Export** tab.

## Evidence extraction and synthesis (Stage 9)

After human review, evidence extraction uses stored full-text pages when available, otherwise the stored abstract. The default subset is `human_include` (human-reviewed `include` decisions), even for papers without a downloadable PDF. Without full text or an abstract, there is nothing to extract.

```bash
litagent extract --project demo --provider ollama
litagent synthesize --project demo --provider ollama
litagent findings --project demo
```

The extraction step stores categorized statements, source quotations, page numbers (when applicable), and a `verified` flag. This flag means that the quoted text matched the supplied source text; **it does not validate scientific interpretation**. Unverified items can be inspected in Streamlit by enabling **Show unverified items too**, but are excluded from synthesis. Synthesis uses verified items from human-included papers and creates supported-ID themes, comparisons, contradictions, and candidate gaps.

To record a human finding review, take the actual numeric finding ID from `litagent findings` and run `litagent finding-review --finding ID --status needs_more_evidence --note "check sources"` (replace `ID` with that number). Saving a note does not start a search. The CLI provider is selected separately for each model call; explicitly use `--provider` when you want to avoid the configured default. Avoid unnecessary `extract --redo` runs: replacing evidence may affect the IDs referenced by earlier findings.

See the [Stage 9 validation record](docs/validation/stage9.md) for observed limitations and manual checks.

## Report generation (Stage 10)

Generate a Markdown state-of-the-art report from the records already stored for a project:

```bash
litagent report --project demo --out data/demo_report.md
```

In Streamlit, use **Export** → **State-of-the-art report (Markdown)**. Report generation does not make new LLM calls. The report includes the review scope, search history, screening, text availability, human-included studies, verified evidence tables, synthesis findings and candidate gaps, limitations, and references.

Text availability distinguishes parsed full text, abstract-only availability, and absence of either. The verified evidence basis is determined from stored evidence, not PDF availability. Unverified evidence remains in the database but is excluded from the evidence tables. Findings retain their human review status; unavailable evidence references are flagged for revalidation. Screening, extraction, and synthesis provenance is reported from stored records, not as a complete audit of externally transmitted data.

The report is a review aid, not a scientifically validated state of the art. Quote verification does not establish semantic support for a claim, and missing-reference warnings do not provide historical evidence versioning. See the [Stage 10 validation record](docs/validation/stage10.md) for the reporting checks and limitations.

## Tests and validation status

```bash
python -m pip check
python -m pytest -q
```

The recorded Stage 10 test suite passed on both systems: **Windows and Bengio (Linux): 127 passed, 3 deselected, 2 xfailed**. GitHub Actions also passed on Linux with Python 3.11, 3.12, and 3.13. The Stage 9 baseline was 117 passed, 2 xfailed on both systems; the Stage 8 Windows baseline was 107 passed, 2 xfailed. The two expected failures concern credential exposure in raw HTTP response content and connection exception messages; they remain unresolved, not successful security fixes.

Live tests are excluded by default. To opt in to real API calls, with the appropriate credentials and provider configured:

```bash
python -m pytest -m live -v
```

OpenAlex and Crossref live discovery tests passed on Bengio, and live screening passed with Ollama (`llama3.1:8b`) on Bengio and Groq on Windows. The LLM test's skip condition reads environment variables before the settings fixture loads `.env`; a configured key in `.env` alone may not prevent a skip. Live tests depend on external service availability and model behavior. See the [Stage 10 validation record](docs/validation/stage10.md), [Stage 9 validation record](docs/validation/stage9.md), and [Stage 8 test evidence](docs/validation/stage8.md#101-recorded-automated-test-outcomes).

The existing `ui_test` corpus contained 21 papers, with 4 parsed PDFs, 5 `not_found` records, and 12 failed downloads (Stage 8). In Stage 9, the separate `hitl` project produced 21 abstract-based evidence items (14 textually verified, 7 unverified) and a synthesis with 9 findings (one subsequently marked `needs_more_evidence`). Bengio passed live local-Ollama extraction and synthesis smoke tests with synthetic inputs. These are small development exercises, **not** scientific accuracy or real-PDF Stage 9 validation. In Stage 10, the `hitl` Markdown report was checked through five reporting corrections: text availability, verified evidence basis, missing-reference warnings (with synthetic regression tests), model provenance, and retention of unverified evidence. The final report recorded 4 human-included papers (3 with abstracts only, 1 without available text, and none with parsed full text). The database and PDFs are not supplied by cloning the repository.

## Data, limitations, and next steps

Research data, PDFs, and `.env` belong outside Git. Keep backups separately; cloning the code does not transfer existing projects. Review logs and exports for sensitive information before sharing them.

Screening is a preliminary title/abstract filter, not scientific full-text eligibility assessment. Source coverage and metadata vary, missing abstracts are possible, and retrieval can fail on stale URLs or restricted endpoints. Extracted text can retain headers, footers, ligatures, and spacing artifacts. BibTeX currently uses generic `@misc` entries and does not fill missing bibliographic metadata. Detailed findings are in the validation documents above.

Next: complete the still-open Stage 9 manual scientific check using a real parsed PDF and the complete isolated Streamlit workflow deferred until after Stage 10. Prompt refinement, placeholder filtering, zero-item completion tracking, and re-extraction reference/version integrity remain documented follow-ups, not implemented fixes. Broader PDF-location fallback, improved diagnostics, manual PDF import, and text preprocessing also remain proposals. Packaging/license and HTTP log-safety remediation remain pending post-Stage 10; do not share unredacted logs in the meantime. Pending historical confirmations stay in the validation records; they are not silently marked complete.

## License metadata pending review

The repository [LICENSE](LICENSE) contains **Apache License 2.0**, while [pyproject.toml](pyproject.toml) currently declares **MIT**. This inconsistency must be resolved with the project maintainers; this documentation update does not choose or change the license. The installation also reported deprecated license-table syntax. Both the consistency review and packaging update remain pending post-Stage 10.

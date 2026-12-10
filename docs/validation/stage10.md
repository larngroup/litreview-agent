# Stage 10 Validation - Report Generation and Automated Validation

**Project:** `litreview-agent` (package: `literature-agent`; CLI: `litagent`)  
**Stage:** 10 of the reference implementation  
**Implementation branch:** `stage10`  
**Base implementation commit:** `ed8d2dc` - `Implement Stage 10 reporting and automated validation`  
**Reporting corrections commit:** `75ca8b0` - `Improve report accuracy and evidence traceability`  
**Package version:** `1.0.0`  
**Validation record updated:** 2026-12-10  
**Status:** Stage 10 functional implementation, reporting corrections, automated tests on Windows and Bengio, GitHub Actions, live service smoke tests, and CLI report inspection completed. Full manual Streamlit workflow and Stage 9 real-PDF scientific validation remain explicitly deferred until after Stage 10.

> **Evidence standard.** A generated report reproduces stored metadata, decisions, evidence and model-proposed findings. It is not a scientifically validated state of the art. Textual quote verification does not establish semantic correctness, and a successful report or test run does not establish exhaustive literature coverage. Research decisions remain human-led.

## 1. Scope and implementation

Stage 10 adds Markdown report generation and automated validation of the integrated literature-review workflow. It builds on the discovery, human-in-the-loop screening, PDF retrieval, evidence extraction and synthesis implemented in the preceding stages.

1. Generate a report from the current project records in SQLite, without requesting additional model-generated text or rerunning the searches, extraction or synthesis.
2. Record the research scope, search history, screening status, human decisions, agreement metrics and model provenance.
3. Distinguish parsed full text, abstract-only availability and absence of text for human-included papers.
4. Identify the source basis of the verified evidence actually represented in the report, independently of text availability.
5. Present verified evidence from human-included papers with evidence IDs, statements, quotes, paper IDs, source basis and page numbers when recorded.
6. Present the latest successful stored synthesis, excluding rejected findings and retaining review statuses, evidence references and gap review notes. Warn when cited evidence is unavailable in the current reporting set.
7. Include review limitations and bibliographic references derived from stored metadata.
8. Expose Markdown reporting through both the CLI and the Streamlit Export tab; add offline end-to-end tests, web-interface smoke tests, optional live tests and continuous integration.

### 1.1 Implementation inventory

| File / component | Responsibility |
| --- | --- |
| `src/literature_agent/reporting/__init__.py` | Reporting package |
| `src/literature_agent/reporting/report.py` | `build_report`: Markdown rendering, evidence and finding references, limitations |
| `src/literature_agent/cli.py` | `report` command, UTF-8 output and `report_generated` event |
| `app/streamlit_app.py` | Markdown download in the Export tab |
| `src/literature_agent/__init__.py`, `pyproject.toml` | Package version `1.0.0`; pytest live marker and default exclusion |
| `tests/test_report.py` | Report generation and five reporting regression tests |
| `tests/test_end_to_end.py` | Offline pipeline integration test |
| `tests/test_streamlit_app.py` | Streamlit AppTest smoke tests |
| `tests/live/__init__.py`, `tests/live/test_live_apis.py` | Explicitly selected real-service tests |
| `.github/workflows/tests.yml` | Automated Linux tests on Python 3.11, 3.12 and 3.13 |
| `CONTRIBUTING.md` | Contribution guidance, test matrix and prompt-version provenance |

### 1.2 CLI and web behavior

Example CLI command:

```bash
litagent report --project hitl --out data/hitl_report.md
```

The command writes UTF-8 Markdown, creates the output parent directory when required and records a `report_generated` event. It does not call an LLM. Generating a report does not re-extract evidence, rerun synthesis or change human review decisions. The CLI does write the execution event to SQLite.

The Streamlit **Export** tab exposes the **State-of-the-art report (Markdown)** download button, using the same `build_report` function. It proposes a file name of `<project_name>_report.md`. The integrated manual browser workflow, including downloading and inspecting this report, is still pending; the button's presence is established by code inspection, not by a completed browser test.

### 1.3 Report organization

| Section | Contents |
| --- | --- |
| 1. Scope | Topic, research question, inclusion and exclusion criteria |
| 2. Search methodology | Source, query, date, run status, retrieved and new counts |
| 3. Screening | Project counts, current-criteria screening, human decisions, agreement and models |
| 4. Full-text access | Three mutually exclusive availability classes; access records for papers without parsed full text |
| 5. Included studies | Human-included paper IDs, short citations, titles, DOI links and verified evidence basis |
| 6. Evidence tables | Verified items grouped by extraction category, with quote and source reference |
| 7. Synthesis | Latest successful synthesis provenance, themes, comparisons and contradictions, with review statuses |
| 8. Candidate research gaps | Non-rejected gaps, supporting/counter-evidence, review status and available reviewer note |
| 9. Limitations of this review | Search scope, missing text, unverified evidence count and recorded provider provenance |
| References | Included papers, sorted by short citation and ID, using stored metadata |

The report is a readable snapshot of the current database state rather than an immutable historical evidence archive. Its generation timestamp changes between runs. Findings with `candidate` or `needs_more_evidence` status may appear; they are not accepted scientific conclusions. Missing bibliographic metadata is represented with fallbacks such as `Anonymous`, `n.d.` and an absent DOI link, rather than a fabricated author, publication date or DOI.

## 2. Implementation history and environments

### 2.1 Git history

| Commit | Description | Purpose |
| --- | --- | --- |
| `29d2efb` | Update Stage 9 documentation and deferred validation plan | Stage 9 documentation baseline / parent of Stage 10 |
| `ed8d2dc` | Implement Stage 10 reporting and automated validation | Base implementation; five reporting issues explicitly recorded as TODOs |
| `75ca8b0` | Improve report accuracy and evidence traceability | Five reporting corrections and five additional regression tests |

The base implementation was committed before the corrections to preserve a distinct reference baseline. The corrections commit changed only `src/literature_agent/reporting/report.py` and `tests/test_report.py` (339 insertions, 24 deletions). Both commits were pushed to `origin/stage10`. The Windows and Bengio terminal outputs confirmed that `HEAD` and `origin/stage10` pointed to `75ca8b0` and the tracked working tree was clean at verification.

No local report files or database contents were included in the corrections commit. Generated `hitl_report*.md` files were retained locally under `data/` for inspection. Credentials and raw HTTP logs are not part of this validation record.

### 2.2 Environments

| Environment | Python | Validation performed |
| --- | --- | --- |
| Personal PC (Windows / PowerShell) | 3.13.12 | Default suite, reporting regression tests, actual `hitl` report generation, Groq live screening |
| Bengio (DEI VM, Ubuntu 20.04.4 LTS) | 3.13.2 in project `.venv` | Default suite, OpenAlex and Crossref live discovery, local Ollama live screening |
| GitHub Actions (`ubuntu-latest`) | 3.11, 3.12, 3.13 | Default suite in all three Python environments |

Bengio continues to use the user-installed Python and project virtual environment; the system Python was not replaced. The first attempted Stage 10 validation was inadvertently run on `stage9` (117 passing tests). It was not counted as Stage 10 validation. After switching to `stage10`, the package was reinstalled and the final commit was tested successfully.

```bash
python -m pip install -e ".[web,dev]"
python -c "import literature_agent; print(literature_agent.__version__)"
python -m pytest -q
git log -2 --oneline
git status
```

The package version printed on Bengio was `1.0.0`. The existing setuptools warning concerning the deprecated `project.license` table remained present. Windows Git LF/CRLF warnings were observed while staging the report corrections; the commit and push succeeded.

## 3. Automated test results

### 3.1 Default suite and regression progression

| Implementation state | Passed | Deselected | Xfailed | Observed time (Windows) |
| --- | ---: | ---: | ---: | ---: |
| Stage 9 | 117 | 0 | 2 | 13.14 s |
| Stage 10 base | 122 | 3 | 2 | 14.08 s |
| Correction 1 | 123 | 3 | 2 | 14.43 s |
| Correction 2 | 124 | 3 | 2 | 15.91 s |
| Correction 3 | 125 | 3 | 2 | 13.78 s |
| Correction 4 | 126 | 3 | 2 | 13.97 s |
| Correction 5 | 127 | 3 | 2 | 13.90 s |

The base Stage 10 adds five passing offline tests (two reporting tests, one full pipeline test and two Streamlit smoke tests). The corrections add five more passing tests. The three deselected tests are marked `live` and deliberately excluded by default, not failed tests.

| Final suite result at `75ca8b0` | Windows | Bengio |
| --- | ---: | ---: |
| Passed | 127 | 127 |
| Deselected | 3 | 3 |
| Expected failures (`xfail`) | 2 | 2 |
| Unexpected failures | 0 | 0 |
| Execution time | 13.90 s | 3.90 s |

The final Windows reporting-only run was `7 passed in 0.18s`:

```bash
python -m pytest tests/test_report.py -v
python -m pytest -q
```

The two pre-existing expected failures concern incomplete redaction of sensitive information in HTTP errors/logging paths. They are **not fixed** by Stage 10.

### 3.2 Offline integration and UI tests

`test_full_pipeline` exercises search -> screening -> review -> full-text retrieval and parsing -> extraction -> synthesis -> report. It uses three fictitious papers, a fake discovery source, a routing provider returning canned model responses, mocked HTTP responses, a generated two-page PDF and temporary storage. The assertions cover:

- Three discovered and screened papers, with human reviews recorded by the test and one excluded paper.
- One parsed PDF and one paper for which an open-access location was not found; two verified evidence items derived from full text and an abstract respectively.
- A successful synthesis containing a theme and a candidate gap.
- Search methodology in the report, a page 2 quote, abstract-source evidence, a bibliographic reference, a candidate gap and the absence of the excluded paper's title.

This test demonstrates software integration with controlled inputs, not a live PDF retrieval or a human scientific review of a real article.

`tests/test_streamlit_app.py` uses Streamlit's `AppTest` and a temporary SQLite database. `test_empty_database_asks_for_a_project` verifies the empty-state prompt. `test_project_page_renders_and_saves_criteria` verifies project rendering and persistence of edited criteria and a human inclusion decision. Neither test runs the complete live browser workflow or independently verifies the report download action.

### 3.3 Continuous integration

The GitHub Actions workflow runs on pushes and pull requests, using `actions/checkout@v4`, `actions/setup-python@v5`, `pip install -e ".[dev]"` and `pytest -q`. The Python matrix is `3.11`, `3.12`, `3.13`, consistent with the project's `requires-python = ">=3.11"` declaration. Python 3.10 is not a supported target in this baseline. Streamlit is included in the `dev` extra.

The workflow run for the corrections commit was checked directly on GitHub:

| Python | Job status | Conclusion |
| --- | --- | --- |
| 3.11 | completed | success |
| 3.12 | completed | success |
| 3.13 | completed | success |

Run: [GitHub Actions - tests, run 48447043899](https://github.com/larngroup/litreview-agent/actions/runs/48447043899). Head commit: `75ca8b083773360e27b7209279fa01635cb9955b`. All three jobs succeeded. Individual job logs were not used to establish exact per-job test counts or timing; these are not asserted here. Live tests are not part of the default CI run.

## 4. Reporting corrections and regression tests

The following issues were identified during inspection of the base `hitl` report and recorded as TODOs before committing the Stage 10 base. Corrections were applied and tested individually, then committed together as `75ca8b0`.

### 4.1 Distinguish available text (report sections 4 and 9)

**Problem:** the original Boolean counter classified every paper without a parsed PDF as analysed from an abstract, including papers without an abstract.

**Correction:** classify each human-included paper as `full_text` when its asset has `parse_status == "parsed"`; otherwise `abstract_only` when a non-blank abstract is stored, or `no_text` when neither condition holds. The same counts are used in section 9. These are availability classifications, not claims about text actually used for extraction. The full-text count relies on the stored parse status; it does not independently verify every page.

**Regression test:** `test_report_distinguishes_text_availability` constructs three synthetic included papers, with one stored parsed asset and page, one abstract-only paper and one paper with no abstract. It asserts the three counts and the corresponding limitations text. Result: 123 default tests passed.

### 4.2 Determine evidence basis from verified items (section 5)

**Problem:** the original table inferred evidence basis from PDF parse status. A paper with no extracted evidence could be labelled `abstract only` or `full text`.

**Correction:** compute each included paper's basis from its stored verified evidence in the reporting set. Display `full text`, `abstract only`, `full text and abstract`, or `No verified evidence`. Rename the column to `Verified evidence basis`.

**Regression test:** `test_report_uses_actual_evidence_basis` stores a parsed asset without evidence and checks `No verified evidence`; it then adds verified abstract evidence and checks `abstract only` despite the parsed asset. Result: 124 default tests passed. This dedicated test exercises those two branches; the offline integration test also exercises a full-text reference. Mixed-basis behavior is implemented but not separately asserted by the dedicated regression test.

### 4.3 Report missing evidence references (sections 7 and 8)

**Problem:** synthesis and gap rendering previously filtered unavailable evidence IDs silently. This could make a historical finding appear fully supported after evidence replacement or a human inclusion change.

**Correction:** keep available references and explicitly list unavailable IDs with a warning that the finding requires revalidation. Section 7 checks supporting IDs of non-rejected themes, comparisons and contradictions, and displays `None available` if no supporting reference can be rendered. Section 8 checks both supporting and counter-evidence IDs for non-rejected gaps.

**Regression test:** `test_report_warns_about_missing_evidence` creates a synthetic stored theme referring to E901 and a gap referring to E902 (support) and E903 (counter-evidence). None exists in the current reporting set. The test asserts the warnings and `Evidence: None available`. Result: 125 default tests passed.

The correction detects unavailable references, not immutable evidence identity. If a previously referenced ID is reused for different content, presence alone cannot detect that change. No evidence versioning, schema migration or automatic synthesis invalidation was implemented. The warning does not change the stored review status. Non-gap counter-evidence is not independently rendered by section 7.

### 4.4 Distinguish provider provenance (section 9)

**Problem:** an external screening flag previously triggered the assertion that titles, abstracts and full-text passages had been sent to an external provider, without evidence establishing all three data transfers.

**Correction:** state that an external model provider was used for screening when the relevant stored screening flag is present. List provider/model/prompt version associated with reported verified evidence, and separately identify the latest stored synthesis provider/model/prompt version (or indicate that no completed synthesis is recorded). State explicitly that provider records are not a complete audit of externally transmitted data.

**Regression test:** `test_report_distinguishes_model_provenance` stores synthetic evidence attributed to Ollama and a synthesis attributed to Groq, checks both provenance strings and the audit limitation, and checks absence of the old broad transmission statement. Result: 126 default tests passed. The test does not populate an external screening record; the external-screening message is observed in the real report. The synthetic regression does not establish actual network behavior.

### 4.5 Distinguish exclusion from deletion (section 9)

**Problem:** the report described unverified evidence items as discarded, although they remained in SQLite.

**Correction:** count unverified evidence across the project (not just currently included papers) and state that it remains stored but is excluded from synthesis and the report's evidence tables. This describes the current evidence-selection policy, not a guarantee about all historical synthesis runs or future replacement operations.

**Regression test:** `test_report_preserves_unverified_evidence` stores one unverified item, checks the count and retention wording, checks that the statement and quote are absent from the report, then reads the database to verify that the row still exists and is unverified. The first attempted run still reported six reporting tests because the edited file had not been saved. After saving, the reporting suite collected seven tests, and the default suite reached 127 passing tests. No failure was hidden or removed.

All five TODOs were removed after the corrections. No extraction/synthesis prompts or SQLite schema were changed in this commit.

## 5. Personal PC: real `hitl` report validation

### 5.1 Reproduction and corpus

The existing `hitl` project was used rather than running a new search, extraction or synthesis. Its Stage 9 evidence and findings are described in [Stage 9 validation](stage9.md). The following commands generated successive local reports for inspection:

```bash
litagent report --project hitl --out data/hitl_report.md
litagent report --project hitl --out data/hitl_report_v2.md
litagent report --project hitl --out data/hitl_report_v3.md
litagent report --project hitl --out data/hitl_report_v4.md
litagent report --project hitl --out data/hitl_report_v5.md
litagent report --project hitl --out data/hitl_report_v6.md
```

The final report's recorded generation time is `2026-12-10T00:16:30+00:00`. The research question is: *How does human feedback during training affect the accuracy of machine-learning models?* The final file was inspected directly. It shows the following values:

| Field | Observed in v6 |
| --- | --- |
| Search history | 17 recorded runs: 16 completed, 1 failed |
| Sources | OpenAlex and Crossref |
| Total retrieved across runs | 79 |
| Unique papers | 17 |
| Model screening (current criteria) | 10 `ok`, 7 `skipped` |
| Human decisions | 4 `include`, 6 `exclude`, 7 not reviewed |
| Model/human agreement | 0.375 on 8 compared papers |
| Recall of human `include` | 1.0 on the recorded comparison set |
| Included papers with parsed full text | 0 |
| Included papers with abstract only | 3 |
| Included papers without available text | 1 |
| Verified evidence items in report | 14 |
| Unverified evidence items in project | 7 |
| Non-rejected findings in report | 9: 4 themes, 2 comparisons, 3 gaps |
| Finding review statuses | 8 `candidate`, 1 `needs_more_evidence` |
| References | 4 human-included papers |

Retrieved counts are totals across search runs, including duplicates. The agreement and recall figures characterize this small comparison set, not overall screening quality or generalizable performance. The four included papers have `not attempted` as their full-text access status in this report, so lack of parsed text is not evidence that open-access copies do not exist.

### 5.2 Included studies and evidence

| Paper | Study | Text availability | Verified evidence basis | Verified items |
| --- | --- | --- | --- | ---: |
| P2 | Xin et al. (2018) | Abstract | abstract only | 5 |
| P3 | Chen et al. (2022) | Neither abstract nor parsed full text | No verified evidence | 0 |
| P7 | Gomez-Carmona et al. (2024) | Abstract | abstract only | 5 |
| P10 | Cui et al. (2021) | Abstract | abstract only | 4 |
| **Total** | | | | **14** |

P3 remains in the included studies and references because its human inclusion decision was not changed. Its lack of available text means it contributes no verified evidence. The reported evidence IDs are E1, E2, E4, E5, E7, E8, E9, E10, E12, E14, E15, E16, E20 and E21. The seven unverified items from Stage 9 do not appear in the evidence tables.

The stored screening provenance is Groq / `openai/gpt-oss-20b` and Ollama / `llama3.1:8b`, both with `screening-v2`. The evidence provenance is Ollama / `llama3.1:8b` (`evidence-v1`), and the synthesis provenance is Groq / `openai/gpt-oss-20b` (`synthesis-v1`). These are records of models associated with this project, not a complete transmission log.

### 5.3 Report revision sequence

| Local file | Purpose / observed change |
| --- | --- |
| `hitl_report.md` (v1) | Initial base report; the four non-parsed papers were incorrectly grouped as abstract-only; the old provider and discarded-evidence wording was present |
| `hitl_report_v2.md` | Corrected availability counts: 0 full text, 3 abstract only, 1 without text |
| `hitl_report_v3.md` | P3 changed to `No verified evidence` |
| `hitl_report_v4.md` | Header changed to `Verified evidence basis`; missing-reference warnings implemented, but not triggered by this corpus |
| `hitl_report_v5.md` | Separate screening, extraction and synthesis provenance; removed broad external-transmission claim |
| `hitl_report_v6.md` | Corrected description of the seven unverified items as retained in the database but excluded from the relevant outputs |

The initial v1 description is based on the recorded base implementation and observations during its original inspection; that file was not reopened for this documentation. Versions v2-v6 were reopened to verify the indicated changes. The absence of missing-reference warnings in the final real report is consistent with the available reference set; the synthetic regression test, not the real corpus, demonstrates warning behavior.

Selected final section 9 lines:

```text
- 3 included papers had only an abstract available.
- 1 included papers had neither an abstract nor parsed full text.
- Unverified evidence items in the project: 7. These items remain stored in the database but are excluded from synthesis and the report's evidence tables.
- An external model provider was used for screening.
- Models associated with reported evidence: ollama/llama3.1:8b (evidence-v1)
- Synthesis provider: groq/openai/gpt-oss-20b (synthesis-v1).
- Provider records do not constitute a complete audit of externally transmitted data.
```

The singular/plural wording in the one-paper count is a minor formatting issue, reproduced as generated. The report remains a draft output.

### 5.4 Scientific interpretation and review status

Finding #7, *Missing direct accuracy impact assessment*, remains marked `needs_more_evidence` with the reviewer note `check Scopus for longitudinal studies`. The note is carried forward from Stage 9; no Scopus query was executed by generating the report. The report still reproduces the stored finding text claiming that no study directly measures the relevant accuracy impact. As explained in Stage 9, this statement is stronger than the small, abstract-based corpus supports.

Similarly, the theme *Accuracy as primary metric* relies on E4, which quotes a mention of desired accuracy, not a demonstrated accuracy measurement. The speedup in E5 refers to workflow execution, not improved model accuracy. Paper P10 is a survey, and the inclusion eligibility of P2 and P10 requires separate human review against the project's criteria.

Stage 10 preserves this existing evidence and finding provenance; it does not rewrite, semantically validate or endorse the scientific conclusions. The report must not be used as evidence of a globally absent research result or as a completed thesis literature review without further human verification.

## 6. Live service validation

### 6.1 Test selection and scope

`tests/live/test_live_apis.py` defines three tests marked `live`. The default pytest configuration excludes them:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-m 'not live'"
markers = ["live: calls real external APIs (run with: pytest -m live)"]
```

The discovery tests use the known article *Deep Residual Learning for Image Recognition* and DOI `10.1109/cvpr.2016.90`. OpenAlex searches for the title with limit 10; Crossref searches for the title plus author terms with limit 20. Each asserts that the DOI appears in the returned records. These checks are sensitive to live service availability and ranking changes.

The LLM test submits a synthetic paper with a title and short illustrative abstract about residual learning, using criteria for image classification with deep neural networks. It asserts both `status == "ok"` and `decision == "include"`. It checks real provider integration and one expected decision; it does not measure screening accuracy over a dataset. It uses no thesis corpus records and does not modify the project SQLite database.

### 6.2 Bengio: live discovery and Ollama screening

```bash
python -m pytest tests/live/test_live_apis.py -m live -k "not llm" -v
LLM_PROVIDER=ollama OLLAMA_MODEL=llama3.1:8b python -m pytest tests/live/test_live_apis.py -m live -k "llm" -v
```

| Command / service | Observed result | Time |
| --- | --- | ---: |
| OpenAlex and Crossref discovery (one invocation) | 2 passed, 1 deselected | 2.26 s total |
| Ollama / `llama3.1:8b` screening | 1 passed, 2 deselected | 16.77 s |

The known DOI was found by both discovery services. The local model returned the expected valid screening decision. Setting the provider and model in front of the command selected them for that process only and did not edit `.env`.

### 6.3 Windows: Groq screening

```powershell
$env:LLM_PROVIDER = "groq"
python -m pytest tests/live/test_live_apis.py -m live -k "llm" -v
# Restore the normal configuration after the temporary override:
Remove-Item Env:LLM_PROVIDER
```

Observed result: `1 passed, 2 deselected in 2.39s`. The test selected Groq through the environment and used the configured model; the pytest output did not identify the model name, so it is not asserted here. The removal command is the recommended cleanup for the temporary override; its execution was not independently confirmed.

All three distinct live tests passed, with the LLM test exercised once for each supported provider. This represents four successful service checks across three test invocations. No additional repetition on the other environment was required for this Stage 10 smoke validation. The tests do not cover every discovery source, PDF download service, model behavior or provider failure mode.

### 6.4 Known live-test limitation

The LLM test's `skipif` reads `GROQ_API_KEY` and `LLM_PROVIDER` directly from the process environment before the module-scoped `settings` fixture calls `load_settings()` to load `.env`. A configuration present only in `.env` can therefore be skipped incorrectly. The actual Groq invocation passed and the Ollama invocation explicitly selected its provider, but these results do not remove the fixture-order issue. A future fix should decide whether to skip after reading the effective settings rather than before the fixture runs. No change was made to the live test during this Stage 10 validation.

## 7. Known limitations, follow-up, and non-goals

| Item | Observed issue / boundary | Disposition |
| --- | --- | --- |
| Scientific interpretation | Verified quotes are matched after case/whitespace normalization, not checked for semantic entailment; stored findings can overstate results or gaps | Human review essential; evaluate controlled prompt/validator changes later |
| Report wording | Module docstring claims the report cannot introduce unsupported claims; introduction says every statement is linked to a source; section 6 says quotes were found verbatim; gap introduction is stronger than a candidate hypothesis warrants | Clarify wording in a later small reporting refinement; do not treat these phrases as scientific guarantees |
| Evidence history | Unavailable-reference warnings do not detect reused IDs or guarantee historical source identity; current report uses current eligible evidence | Assess versioning, stable identities, invalidation and revalidation after re-extraction |
| Report completeness | Section 7 does not render separate counter-evidence or review notes for non-gap findings; latest successful synthesis is not necessarily current for revised criteria or evidence | Consider richer provenance and stale-run indicators later |
| Access classification | `parsed` is a stored status, not independent proof of usable pages; no-text count is not a claim about external availability | Document; keep availability and actual evidence basis separate |
| Test coverage | Five targeted regressions and offline integration passed, but not all combinations and historical states are independently tested | Extend coverage when addressing those cases; do not claim exhaustive validation |
| Live test skipping | Environment check can occur before dotenv configuration loads; live results can vary with services and models | Correct fixture/skip logic in follow-up if needed |
| Stage 9 extraction | Placeholder filtering, zero-item completion tracking, misleading no-text diagnostic and prompt evaluation remain open | Retain Stage 9 follow-up; no prompt changes in Stage 10 |
| Real-PDF Stage 9 validation | Actual parsed-PDF extraction and scientific page/quote/statement inspection not completed | **After Stage 10:** perform agreed real-PDF check, e.g. `ui_test` paper #119 |
| Streamlit | AppTest passes, but full isolated manual browser flow including report download not completed | **After Stage 10:** run complete isolated UI workflow without modifying historical data |
| HTTP logging | Two existing security `xfail` tests remain | **After Stage 10:** fix sensitive-detail redaction; avoid sharing raw logs or secrets |
| Packaging/licensing | `LICENSE` contains Apache-2.0 while `pyproject.toml` declares MIT; deprecated TOML license table remains | **After Stage 10:** agree on license, align notices and metadata, modernize SPDX declaration |

Bengio's setuptools build warning stated that deprecated license-table calls need updating by 2027-02-18. This is the deadline printed by the observed build tooling, not a failure of the installation. Stage 10 deliberately leaves the license decision and HTTP logging-security changes outside the reporting corrections commit.

The manually inspected `hitl` report is entirely abstract-based, and the offline full-text test uses a synthetic PDF. Neither substitutes for the deferred scientific validation of an actual parsed paper. The package version `1.0.0` identifies the implementation baseline; it does not by itself establish production readiness, scientific validity or security hardening.

## 8. Acceptance summary and next action

**Completed and evidenced**

- [x] Stage 10 base committed and pushed on `stage10` (`ed8d2dc`).
- [x] Five reporting corrections and five regression tests committed and pushed (`75ca8b0`).
- [x] CLI report generated from the real `hitl` project; final v6 output inspected.
- [x] Human inclusion, evidence basis, provider provenance, finding statuses and gap reviewer note preserved in the inspected report.
- [x] Missing evidence reference warnings validated with synthetic stored findings.
- [x] Windows and Bengio default suites: **127 passed, 3 deselected, 2 xfailed** on each.
- [x] Offline end-to-end pipeline and two Streamlit AppTest checks passed as part of the default suite.
- [x] GitHub Actions run succeeded on Python 3.11, 3.12 and 3.13.
- [x] OpenAlex and Crossref live discovery tests passed on Bengio.
- [x] Real LLM screening smoke test passed using Ollama on Bengio and Groq on Windows.
- [x] Remaining limitations and deferred validation tasks recorded.

**Documentation closure**

- [ ] Review the Stage 10 README update and this validation document; commit and push documentation on `stage10`.

**Deferred by agreement (not Stage 10 functional acceptance blockers)**

- [ ] Inspect extraction from a real parsed PDF, including page-level quotation matching and scientific statement interpretation.
- [ ] Complete an isolated end-to-end Streamlit workflow: project creation, discovery, screening, human review, full text, evidence, synthesis, finding review and export/report download.
- [ ] Resolve the license inconsistency and packaging deprecation.
- [ ] Fix the known HTTP logging-security failures and verify sensitive-data redaction.
- [ ] Evaluate evidence versioning, missing-information placeholders, zero-item processing state, prompt quality and report wording; address the live-test fixture-order issue.

**Conclusion:** Stage 10 is a tested functional baseline for generating a traceable Markdown literature-review draft from stored records. The agreed automated, live-service and CLI reporting validation is complete. The documentation commit remains the final Stage 10 closure step. The deferred real-PDF scientific check and integrated manual Streamlit workflow remain open, and the known security, licensing and scientific limitations must not be represented as resolved.

**Related documents:** [Stage 9 validation](stage9.md) · [Stage 8 validation](stage8.md) · [Stage 7 validation](stage7.md) · [Earlier stages](stages1-6.md).

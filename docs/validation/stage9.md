# Stage 9 Validation - Evidence Extraction and Cross-Paper Synthesis

**Project:** `litreview-agent` (package: `literature-agent`; CLI: `litagent`)  
**Stage:** 9 of the reference implementation  
**Implementation branch:** `stage9`  
**Implementation commit:** `66b3132` - `Implement Stage 9 evidence extraction and synthesis`  
**Validation record updated:** 2026-12-05  
**Status:** Stage 9 implementation and automated/inference smoke tests completed on Windows and Bengio (Linux). A manual scientific check using a *real, parsed PDF* remains open for Stage 9. A complete isolated Streamlit workflow is explicitly deferred until after Stage 10.

> **Evidence standard.** Passing tests and matching a quote to source text do not prove that the extracted statement, research interpretation, or synthesis is scientifically correct. Automated checks, real LLM calls, user observations, and untested behavior are distinguished below. Research decisions remain human-led.

## 1. Scope and implementation

Stage 9 adds structured evidence extraction and cross-paper synthesis to the previously implemented discovery, screening, human review, and Stage 8 PDF pipeline.

1. Select papers in a project. The default extraction subset is `human_include`: papers explicitly marked `include` in human review. They do **not** necessarily have a downloaded PDF.
2. Extract from stored full-text pages when available; otherwise use the stored abstract. No source text means no extraction.
3. Ask the configured LLM to produce a category, short statement, verbatim quote, and page number (or null for an abstract). Categories: `objective`, `method`, `dataset`, `metric`, `result`, `limitation`, `future_work`.
4. Check whether each quote occurs in the supplied text after whitespace and case normalization; quotes shorter than 15 normalized characters do not pass. In full-text mode, the claimed page may be corrected if the quote is found on another supplied page.
5. Store both verified and unverified evidence items in SQLite. Unverified items remain available for inspection but are excluded from synthesis.
6. Synthesise themes, comparisons, contradictions, and candidate research gaps from **verified evidence belonging to human-included papers**. Every finding must refer to provided evidence IDs. Unknown IDs are discarded; findings lacking adequate valid support are rejected.
7. Store synthesis runs and findings; allow human review statuses `candidate`, `accepted`, `rejected`, and `needs_more_evidence`.
8. Expose the workflow through the CLI and the Streamlit **Evidence & synthesis** tab.

The extraction and synthesis prompt versions are `evidence-v1` and `synthesis-v1`. Structured responses are validated with strict JSON schemas. Synthesis accepts up to 300 evidence items per run and flags truncation.

### 1.1 Implementation inventory

| File / component | Responsibility |
| --- | --- |
| `src/literature_agent/evidence/extract.py` | Extraction prompt and schema, chunking, quote matching, source basis |
| `src/literature_agent/evidence/store.py` | Evidence persistence, synthesis runs, findings, and human finding reviews |
| `src/literature_agent/synthesis/synthesize.py` | Synthesis prompt, reference-ID filtering, candidate gaps |
| `src/literature_agent/pipeline.py` | `run_extraction` and `run_synthesis`, paper selection, events, counts |
| `src/literature_agent/storage/database.py` | SQLite evidence and synthesis tables |
| `src/literature_agent/screening/parsing.py` | Strict nested schema support |
| `src/literature_agent/cli.py` | `extract`, `synthesize`, `findings`, `finding-review` |
| `app/streamlit_app.py` | Evidence table, synthesis, findings, review controls |
| `tests/test_evidence.py` | Extraction and quote-verification automated tests |
| `tests/test_synthesis.py` | Synthesis and finding-review automated tests |

### 1.2 CLI and web behavior

Example commands:

```bash
litagent extract --project hitl --provider ollama
litagent synthesize --project hitl --provider ollama
litagent findings --project hitl
litagent finding-review --finding 7 --status needs_more_evidence --note "check Scopus for longitudinal studies"
```

A model provider is selected **separately for each model-calling command**. An earlier extraction through Ollama does not change the default provider for subsequent synthesis. The real `hitl` synthesis described below used Groq because `--provider` was not specified.

Streamlit shows verified evidence by default; enabling **Show unverified items too** displays both groups. A model screening suggestion of `include` does not itself constitute human inclusion.

## 2. Environments and implementation state

| Environment | Python | Actual model tests | Stage 9 test suite |
| --- | --- | --- | --- |
| Personal PC (Windows / PowerShell) | 3.13.2 | Ollama `llama3.1:8b` extraction; Groq `openai/gpt-oss-20b` synthesis on `hitl` | 117 passed, 2 xfailed, 13.14 s |
| Bengio (DEI VM, Ubuntu 20.04.4 LTS) | 3.13.2 in project `.venv` | Local Ollama `llama3.1:8b` extraction and synthesis on synthetic examples | 117 passed, 2 xfailed, 4.27 s |

Bengio used a user-installed Python rather than replacing the system Python. The project was installed in editable mode:

```bash
python -m pip install -e ".[web,dev]"
```

Git verification before VM testing:

- Stage 9 implementation committed and pushed on `stage9` as `66b3132`.
- Bengio checked out and fast-forwarded the same branch to `66b3132`.
- Both reported a clean tracked working tree at the check.
- `.env` was not tracked; the only tracked file under `data/` was `data/.gitkeep`. Local SQLite data and PDFs were **not** transferred through Git.

## 3. Automated test results

On both Windows and Bengio:

```bash
python --version
python -m pytest -q
```

| Result | Windows | Bengio |
| --- | ---: | ---: |
| Passed | 117 | 117 |
| Expected failures (`xfail`) | 2 | 2 |
| Unexpected failures | 0 | 0 |
| Execution time | 13.14 s | 4.27 s |

Stage 8 had 107 passed and 2 xfailed. Stage 9 added ten passing tests: seven in `tests/test_evidence.py` and three in `tests/test_synthesis.py`.

These tests check strict schemas, quote matching/page correction, chunking, abstract/full-text branches, invalid responses, evidence persistence and skipping, rejection of unsupported synthesis references, filtering to verified evidence from human-included papers, and persistence of finding reviews. The automated tests use fake/controlled providers; they do **not** measure real-model semantic accuracy.

The two existing `xfail` cases relate to incomplete protection of sensitive details in certain HTTP errors/logging paths. These were known before Stage 9 and are recorded in the Stage 8 validation.

## 4. Personal PC: real `hitl` project validation

### 4.1 Extraction

```bash
litagent extract --project hitl --provider ollama
```

Provider/model: Ollama / `llama3.1:8b`; prompt `evidence-v1`; default `human_include` subset. Four selected papers: #2, #3, #7 and #10.

| Paper | Source available to extraction | Items | Verified | Unverified |
| --- | --- | ---: | ---: | ---: |
| #2 - *Accelerating Human-in-the-loop Machine Learning* | Abstract | 7 | 5 | 2 |
| #3 | Neither abstract nor full-text pages | 0 | 0 | 0 |
| #7 | Abstract | 7 | 5 | 2 |
| #10 | Abstract | 7 | 4 | 3 |
| **Total** | | **21** | **14** | **7** |

The extraction summary was `{'papers': 4, 'items': 21, 'verified': 14, 'unverified': 7, 'errors': 1}`. The only error was lack of input text for paper #3; it was **not** a model connection failure. The system recorded an `extraction_errors` event.

**Original note preserved:** When neither full-text pages nor an abstract are available, extraction returns no items and records an `extraction_errors` event. The progress/log summary nevertheless labels the basis as `abstract`; this label does not imply that an abstract was available or processed.

A related issue: `papers_with_evidence` considers a paper already processed only if it has stored evidence rows for the current prompt version. A zero-item paper (such as #3) can therefore be selected on a later run even without `--redo`. The user observed a later one-paper extraction attempt; its identity was not independently confirmed from the new log.

### 4.2 Manual evidence inspection

The complete Streamlit CSV export contained 21 evidence rows: 14 `verified=1` and seven `verified=0`. Inspection of the actual export established:

| Paper | Unverified evidence IDs | Stored quote |
| --- | --- | --- |
| #2 | E3, E6 | Literal text `null` |
| #7 | E11, E13 | Literal text `null` |
| #10 | E17, E18, E19 | Empty string |

These items assert absent information instead of supplying source quotes. They failed textual verification and did not enter the synthesis. The existing extraction prompt already says to omit categories that are not supported by source text, but the model did not consistently obey that instruction.

All five verified quotes for paper #2 were present in its stored abstract. **Quote presence is not semantic validation**:

- **E2 (method):** supported description of tracking workflow changes and intermediate results.
- **E5 (result):** appropriately reported speedups up to 10x, not a measured improvement in model accuracy.
- **E4 (metric):** treated the mention of desired accuracy as a measured evaluation metric, although the abstract did not present a direct accuracy measurement.
- **E7 (future_work):** inferred future work from Helix being preliminary; the quote did not explicitly identify a future research task.
- **E1 (objective):** a broadly plausible objective, but the selected quote described the problem more directly than the intended objective.

Thus textual quote checks successfully rejected the observed invalid placeholders, while scientific interpretation and category choice still required human review.

### 4.3 Cross-paper synthesis and human review

```bash
litagent synthesize --project hitl
litagent findings --project hitl
```

Because `--provider` was omitted, this actual run used **Groq** / `openai/gpt-oss-20b`, not the extraction provider Ollama.

| Field | Observed value |
| --- | --- |
| `status` | `ok` |
| `run_id` | 1 |
| Verified evidence used | 14 |
| Findings | 9 |
| Rejected findings without valid evidence | 0 |
| Dropped invalid references | 0 |
| Truncated | `false` |
| Error | `null` |

Findings included themes, comparisons and candidate gaps; no contradiction was required.

Finding #7, *Missing direct accuracy impact assessment*, was marked `needs_more_evidence` with note `check Scopus for longitudinal studies`. The state persisted and appeared in CLI/Streamlit. The note was **not** an automatic Scopus search.

The finding stated: *“No study directly measures how human feedback during training affects model accuracy.”* Its cited evidence described workflow speedups (paper #2), qualitative user involvement (paper #7), and an organizing framework for interactions (paper #10). The **supplied abstract-derived evidence** did not establish a direct quantitative accuracy effect, but it could not justify the global claim that no study in the wider literature had measured one.

A safer, human-reviewed interpretation is:

> The evidence extracted from this small, abstract-based corpus does not establish a direct quantitative assessment of how human feedback during training affects model accuracy. Full-text review and broader literature searches are required before treating this as a genuine research gap.

Additional limitations:

- E15 and E16 are similar evidence from the **same paper #10**, not independent studies.
- Paper #10 is described as a survey; eligibility under the project's empirical-study criterion warrants separate human review.
- Paper #2 screening may have conflated system feedback to researchers with human feedback delivered during model training. Its inclusion eligibility was not resolved by these Stage 9 checks.

## 5. Bengio: local Ollama integration smoke tests

These manual tests directly invoked actual Stage 9 functions with local Ollama using **synthetic, non-persistent inputs**. They did not modify the SQLite projects and were not measurements of scientific truth.

### 5.1 Extraction smoke test

Input: fictitious abstract describing researchers correcting labels between training rounds, followed by a synthetic accuracy change from 70% to 82% on 100 samples.

Call: `extract_evidence(..., pages=None, abstract=abstract, provider=get_provider(load_settings(), name="ollama", model="llama3.1:8b"))`.

Observed output:

```text
Items: 5
Verified: 5
Errors: []
objective | verified: True
method | verified: True
dataset | verified: True
metric | verified: True
result | verified: True
```

This confirms the real local-model call, structured response processing, and quote matching for this synthetic example. It does not show that the fabricated experiment occurred.

### 5.2 Synthesis smoke test

Input: three fabricated evidence entries: E101 and E102 from paper 901 (100 samples, accuracy 70% to 82% after feedback), and E103 from paper 902 (200 samples, accuracy 75% to 78% after relabeling).

Call: `synthesise(items, topic, research_question, provider)` using local Ollama `llama3.1:8b`.

Observed output:

```text
Status: ok
Findings: 2
Errors: None
Dropped references: 0

theme: Importance of Human Feedback
Supporting IDs: [102, 103]

comparison: Effectiveness of Human Feedback
Supporting IDs: [102, 103]
```

Both findings used provided evidence IDs. The theme nevertheless described human feedback as *crucial*, and the comparison claimed effectiveness was *consistent across different experiment sizes*. These formulations are stronger than two synthetic examples support and illustrate semantic overreach.

**Test classification:** Manual integration smoke tests. Exact-output assertions against a live LLM are not added to the deterministic default pytest suite; that suite uses fake providers. These inputs and outputs are documented for reproducibility.

## 6. Known limitations, follow-up, and non-goals

| Item | Observed issue / boundary | Disposition |
| --- | --- | --- |
| Quote verification | Case/whitespace substring matching is not semantic verification; typography may cause false negatives | Document; evaluate enhancements later |
| Missing-information placeholders | Model returned literal `null` / empty quotations for unsupported categories | Remain unverified and excluded; consider filtering earlier |
| Overbroad research gaps | LLM may describe an absence in the supplied sample as absence in the global literature | Human review essential; consider controlled prompt/validator comparison |
| No source text | #3 generated no evidence but remained eligible for repeat extraction | Improve processed/no-content state later |
| Misleading basis label | Progress/log shows `basis=abstract` despite no abstract | Diagnostic fix candidate |
| Re-extraction integrity | `--redo` replaces evidence rows; new evidence IDs could invalidate references in older stored findings | Avoid casual reruns; assess versioning/reference integrity |
| Eligibility | Some human-included `hitl` records may not fully meet scientific inclusion criteria | Researcher review required |
| Real-PDF Stage 9 validation | Tests cover full-text pages with controlled inputs; no separately inspected Stage 9 manual extraction/synthesis from a real parsed PDF was recorded | **Agreed Stage 9 follow-up**: inspect a parsed PDF (e.g., `ui_test` paper #119), page-level quotes, and statements |
| Web UI | Evidence export, display/review, extraction button observed; full end-to-end UI test not separately recorded | **After Stage 10**: run one complete isolated Streamlit workflow; explicitly deferred by user decision |
| Packaging/licensing | `project.license` TOML table triggers setuptools deprecation warning; metadata says MIT but `LICENSE` contains Apache-2.0 | **After Stage 10**: decide on the license, align files, and modernize SPDX metadata |
| HTTP logging | Two known expected-failure security tests remain | **After Stage 10**: fix redaction; meanwhile do not expose raw logs or credentials |
| Final report generation | Stage 9 stores evidence/findings but does not generate a formatted final literature-review report | Stage 10 responsibility |

No prompt changes were made during this validation. Both prompts already contain guidance against unsupported conclusions and evidence-less categories; any changes should be evaluated on a fixed corpus instead of assumed safe. Prompt wording, placeholder filtering, zero-item completion tracking, and evidence ID/version integrity are explicitly recorded for future improvement, **not changes required before finishing the current Stage 9 manual checks**.

## 7. Acceptance summary and next action

**Completed and evidenced**

- [x] Stage 9 implementation committed on `stage9` (`66b3132`).
- [x] Automated tests passed on Windows and Bengio: **117 passed, 2 xfailed** on each.
- [x] Actual Ollama extraction on the `hitl` abstract corpus on Windows.
- [x] Actual Groq synthesis on that corpus with 14 verified evidence items.
- [x] All seven unverified placeholders inspected in the evidence export.
- [x] A candidate gap finding reviewed and persistently marked `needs_more_evidence`.
- [x] Actual local Ollama extraction and synthesis called successfully on Bengio with synthetic inputs.
- [x] Technical and scientific limitations documented without asserting automatic scientific accuracy.

**Open for Stage 9 validation (agreed)**

- [ ] **Real-PDF scientific check:** run Stage 9 extraction on a previously parsed, actual Stage 8 PDF (e.g., `ui_test` paper #119). Compare selected page numbers, exact quotes, and the scientific meaning of statements directly with that PDF. This was agreed as a useful additional check; it has **not** been executed yet.


**Deferred by decision (not Stage 9 blockers)**

- [ ] **After Stage 10 - full Streamlit workflow:** test the entire UI flow on an isolated project, without changing historical test data. Intentionally deferred; not a Stage 9 acceptance blocker.

- [ ] **Later technical improvement:** evaluate prompt wording, placeholder filtering, zero-item completion tracking, and re-extraction evidence-ID/reference/version integrity. Record the issues now; do not implement untested changes during closure.
- [ ] **After Stage 10:** resolve license metadata/inconsistency and HTTP logging-security problems. These remain known issues; avoid publishing sensitive raw logs or distributing the tool as security-hardened before remediation.
- [ ] **Stage 10:** implement formatted report generation using stored, human-reviewed evidence and findings.

**Conclusion:** Stage 9 is a tested, usable **functional baseline** for evidence extraction and evidence-ID-grounded synthesis. It is not a validated automatic scientific reviewer and does not establish comprehensive literature coverage. The agreed real-PDF scientific check remains pending for Stage 9 and must not be reported as completed. The full isolated Streamlit workflow is deliberately postponed until after Stage 10, together with the other explicitly deferred improvements.

**Related documents:** [Stage 8 validation](stage8.md) · [Earlier stages](stages1-6.md) · [Stage 7 validation](stage7.md).

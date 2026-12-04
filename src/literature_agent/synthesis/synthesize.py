"""Cross-paper synthesis grounded in stored, verified evidence items.

The model only sees evidence items with IDs (E1, E2, ...). Every finding must cite
IDs; references to unknown IDs are removed and findings left without evidence are
discarded. Gaps are stored as 'candidate': a gap in OUR corpus is not proof that the
gap exists in the literature, so a human must check it (status accepted/rejected).
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..screening.parsing import ResponseParseError, parse_model_output, strict_json_schema

PROMPT_VERSION = "synthesis-v1"
MAX_EVIDENCE_ITEMS = 300

SYSTEM_PROMPT = """You write the analytical core of a literature review from numbered evidence items.
Rules:
- Use ONLY the evidence items given. Every finding must cite the IDs (like "E12") it rests on.
- Themes: recurring topics or approaches across papers.
- Comparisons: how methods, datasets or results differ between papers.
- Contradictions: evidence items that disagree with each other.
- Gaps: questions the evidence leaves open. Cite supporting items and, where they exist, items that
  partly address the gap (counter_evidence). Phrase gaps as candidates, e.g. "In this corpus, no study ...".
- Do not claim that anything is novel or unstudied in the wider literature.
- Reply with a single JSON object and nothing else."""


class Finding(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    text: str = Field(min_length=10, max_length=2000)
    evidence_ids: list[str]


class Gap(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    text: str = Field(min_length=10, max_length=2000)
    supporting_evidence_ids: list[str]
    counter_evidence_ids: list[str]


class SynthesisOutput(BaseModel):
    themes: list[Finding]
    comparisons: list[Finding]
    contradictions: list[Finding]
    gaps: list[Gap]


SYNTHESIS_SCHEMA = strict_json_schema(SynthesisOutput)


def format_evidence(items: list[dict]) -> str:
    lines = []
    for item in items:
        where = f"p.{item['page']}" if item["page"] else item["basis"]
        lines.append(f"E{item['id']} [paper {item['paper_id']} ({item['paper_year'] or 'n.d.'}), {where}] "
                     f"({item['category']}) {item['statement']}")
    return "\n".join(lines)


def _valid_ids(raw_ids: list[str], known: set[int]) -> tuple[list[int], int]:
    valid, dropped = [], 0
    for raw in raw_ids:
        text = str(raw).strip().upper().removeprefix("E")
        if text.isdigit() and int(text) in known and int(text) not in valid:
            valid.append(int(text))
        else:
            dropped += 1
    return valid, dropped


def synthesise(items: list[dict], topic: str, research_question: str, provider) -> dict:
    """Return {'status', 'findings', 'dropped_refs', 'rejected', 'truncated', 'raw', 'error'}."""
    truncated = len(items) > MAX_EVIDENCE_ITEMS
    items = items[:MAX_EVIDENCE_ITEMS]
    result = {"status": "failed", "findings": [], "dropped_refs": 0, "rejected": 0,
              "truncated": truncated, "raw": None, "error": None, "n_evidence": len(items)}
    if not items:
        result["error"] = "No verified evidence items to synthesise."
        return result
    user = (f"Review topic: {topic}\nResearch question: {research_question or '(not specified)'}\n\n"
            f"Evidence items:\n{format_evidence(items)}\n\n"
            'Return JSON: {"themes": [{"title", "text", "evidence_ids"}], "comparisons": [...], '
            '"contradictions": [...], "gaps": [{"title", "text", "supporting_evidence_ids", "counter_evidence_ids"}]}')
    try:
        response = provider.generate(SYSTEM_PROMPT, user, json_schema=SYNTHESIS_SCHEMA)
        result["raw"] = response.text
        output = parse_model_output(response.text, SynthesisOutput)
    except ResponseParseError as exc:
        result["error"] = str(exc)
        return result
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result

    known = {item["id"] for item in items}
    groups = (("theme", output.themes), ("comparison", output.comparisons),
              ("contradiction", output.contradictions))
    for kind, findings in groups:
        for finding in findings:
            ids, dropped = _valid_ids(finding.evidence_ids, known)
            result["dropped_refs"] += dropped
            if not ids or (kind == "contradiction" and len(ids) < 2):
                result["rejected"] += 1
                continue
            result["findings"].append({"kind": kind, "title": finding.title, "text": finding.text,
                                       "supporting_ids": ids, "counter_ids": []})
    for gap in output.gaps:
        support, dropped_a = _valid_ids(gap.supporting_evidence_ids, known)
        counter, dropped_b = _valid_ids(gap.counter_evidence_ids, known)
        result["dropped_refs"] += dropped_a + dropped_b
        if not support:
            result["rejected"] += 1
            continue
        result["findings"].append({"kind": "gap", "title": gap.title, "text": gap.text,
                                   "supporting_ids": support, "counter_ids": counter})
    result["status"] = "ok"
    return result

import json

import pytest

from literature_agent import pipeline
from literature_agent.evidence import store as evidence_store
from literature_agent.evidence.extract import EvidenceItem
from literature_agent.storage import database as db
from literature_agent.synthesis.synthesize import synthesise
from tests.conftest import FakeProvider

ITEMS = [{"id": 1, "paper_id": 10, "paper_year": 2020, "page": 3, "basis": "full_text", "category": "method",
          "statement": "Active learning with expert annotators."},
         {"id": 2, "paper_id": 11, "paper_year": 2022, "page": None, "basis": "abstract", "category": "result",
          "statement": "Crowd workers matched expert accuracy."},
         {"id": 3, "paper_id": 12, "paper_year": 2023, "page": 5, "basis": "full_text", "category": "result",
          "statement": "Crowd workers were far less accurate than experts."}]


def output(**parts):
    base = {"themes": [], "comparisons": [], "contradictions": [], "gaps": []}
    base.update(parts)
    return json.dumps(base)


def finding(title, ids):
    return {"title": title, "text": f"Text about {title}.", "evidence_ids": ids}


def test_invalid_and_unsupported_findings_are_removed():
    provider = FakeProvider([output(
        themes=[finding("Annotator expertise", ["E1", "E2", "E99"]), finding("Invented theme", ["E42"])],
        contradictions=[finding("Crowd accuracy", ["E2", "E3"]), finding("Lonely", ["E2"])],
        gaps=[{"title": "Long-term effects", "text": "In this corpus no study follows annotators over time.",
               "supporting_evidence_ids": ["E1"], "counter_evidence_ids": ["E2"]},
              {"title": "Unsupported gap", "text": "Something with no evidence at all.",
               "supporting_evidence_ids": [], "counter_evidence_ids": []}])])
    result = synthesise(ITEMS, "HITL", "Q?", provider)
    assert result["status"] == "ok"
    kinds = [(f["kind"], f["title"], f["supporting_ids"]) for f in result["findings"]]
    assert kinds == [("theme", "Annotator expertise", [1, 2]), ("contradiction", "Crowd accuracy", [2, 3]),
                     ("gap", "Long-term effects", [1])]
    assert result["rejected"] == 3 and result["dropped_refs"] == 2
    assert "E3 [paper 12 (2023), p.5]" in provider.calls[0]["user"]


def test_no_evidence_means_no_synthesis():
    result = synthesise([], "t", "", FakeProvider([]))
    assert result["status"] == "failed" and "No verified evidence" in result["error"]


def test_run_synthesis_uses_only_verified_evidence_of_included_papers(conn, project_id, make_paper):
    inc = db.add_paper(conn, project_id, None, make_paper()).paper_id
    exc = db.add_paper(conn, project_id, None, make_paper(source_id="W2", doi="10.1/b",
                                                          title="An excluded paper with a long title")).paper_id
    db.add_review(conn, project_id, inc, "include")
    db.add_review(conn, project_id, exc, "exclude")
    for pid in (inc, exc):
        evidence_store.replace_evidence(conn, project_id, pid, [
            EvidenceItem("method", f"Method of {pid}.", "quote text long enough", 1, "full_text", True),
            EvidenceItem("result", f"Unverified {pid}.", "made up", 1, "full_text", False)],
            provider="fake", model="m", prompt_version="evidence-v1")
    verified_ids = [e["id"] for e in evidence_store.evidence_for_project(conn, project_id) if e["paper_id"] == inc]
    provider = FakeProvider([output(gaps=[{"title": "Gap", "text": "In this corpus nobody did X.",
                                           "supporting_evidence_ids": [f"E{verified_ids[0]}"],
                                           "counter_evidence_ids": []}])])
    summary = pipeline.run_synthesis(conn, project_id, provider)
    assert summary["status"] == "ok" and summary["evidence_items_used"] == 1
    assert f"Method of {exc}" not in provider.calls[0]["user"] and "Unverified" not in provider.calls[0]["user"]
    run, findings = evidence_store.latest_synthesis(conn, project_id)
    assert findings[0]["status"] == "candidate"
    evidence_store.review_finding(conn, findings[0]["id"], "accepted", "checked in Scopus too")
    assert evidence_store.latest_synthesis(conn, project_id)[1][0]["status"] == "accepted"
    with pytest.raises(ValueError):
        evidence_store.review_finding(conn, 999, "accepted")

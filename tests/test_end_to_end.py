"""The whole pipeline, offline: search -> screen -> review -> full text -> evidence -> synthesis -> report."""

import json

import httpx

from literature_agent import pipeline
from literature_agent.evidence.store import latest_synthesis
from literature_agent.models import Paper
from literature_agent.reporting.report import build_report
from literature_agent.storage import database as db
from tests.conftest import FakeResponse, FakeSource, mock_http
from tests.pdf_helpers import make_pdf


class RoutingProvider:
    """Answers each task (screening, extraction, synthesis) with a canned reply."""

    name, model, is_external, temperature = "fake", "fake-model", False, 0.0

    def __init__(self):
        self.calls = []

    def generate(self, system, user, json_schema=None):
        self.calls.append(system[:40])
        if "screening" in system:
            decision = "exclude" if "Unrelated" in user else "include"
            return FakeResponse(json.dumps({"decision": decision, "reason": "r",
                                            "matched_inclusion": [], "matched_exclusion": []}))
        if "extract research evidence" in system:
            if "[Page" in user:
                return FakeResponse(json.dumps({"items": [
                    {"category": "limitation", "statement": "Small sample.",
                     "quote": "only twelve participants", "page": 2}]}))
            return FakeResponse(json.dumps({"items": [
                {"category": "method", "statement": "Uses crowd workers.",
                 "quote": "crowd workers label images", "page": None}]}))
        ids = [line.split()[0] for line in user.splitlines() if line[:1] == "E" and line[1:2].isdigit()]
        return FakeResponse(json.dumps({
            "themes": [{"title": "Annotation", "text": "Papers study who annotates.", "evidence_ids": ids}],
            "comparisons": [], "contradictions": [],
            "gaps": [{"title": "Long-term studies", "text": "In this corpus no study runs longer than a month.",
                      "supporting_evidence_ids": ids[:1], "counter_evidence_ids": []}]}))


def test_full_pipeline(conn, tmp_path):
    project_id = db.create_project(conn, "e2e", "human-in-the-loop labelling", "Who labels best?",
                                   ["empirical study"], ["editorial"])
    source = FakeSource("openalex", [
        Paper(source="openalex", source_id="W1", doi="10.1/open", title="Human in the loop labelling at scale",
              year=2022, authors=["Ada Lovelace"], abstract="We study experts labelling medical images."),
        Paper(source="openalex", source_id="W2", doi="10.1/closed", title="Crowd labelling for vision datasets",
              year=2021, authors=["Alan Turing", "Grace Hopper"], abstract="Here crowd workers label images."),
        Paper(source="openalex", source_id="W3", doi="10.1/other", title="Unrelated paper about soil chemistry",
              year=2020, abstract="Soil."),
    ])
    assert pipeline.run_search(conn, project_id, "hitl", 10, source)["new"] == 3
    provider = RoutingProvider()
    assert pipeline.run_screening(conn, project_id, provider) == {"ok": 3}
    for paper in db.project_papers(conn, project_id):
        decision = paper["screening"]["decision"]            # a human confirms the model here
        db.add_review(conn, project_id, paper["id"], decision, "checked")

    pdf = make_pdf(["Human in the loop labelling at scale.", "Limitations: only twelve participants."])

    def oa_router(request):
        if "doi:10.1/open" in str(request.url):
            return httpx.Response(200, json={"open_access": {"is_oa": True}, "best_oa_location": {
                "is_oa": True, "pdf_url": "https://repo.example/1.pdf", "landing_page_url": None,
                "license": "cc-by", "version": "publishedVersion"}})
        return httpx.Response(404)

    http, _ = mock_http(oa_router)
    downloads = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=pdf)))
    assert pipeline.run_fulltext(conn, project_id, http=http, data_dir=tmp_path, download_client=downloads) == {
        "parsed": 1, "not_found": 1}

    counts = pipeline.run_extraction(conn, project_id, provider)
    assert counts["papers"] == 2 and counts["verified"] == 2
    assert pipeline.run_synthesis(conn, project_id, provider)["status"] == "ok"
    _, findings = latest_synthesis(conn, project_id)
    assert {f["kind"] for f in findings} == {"theme", "gap"}

    report = build_report(conn, project_id)
    assert "## 2. Search methodology" in report and "| openalex | hitl |" in report
    assert "only twelve participants" in report and "p. 2; full text" in report
    assert "abstract only" in report and "not** a claim that no study exists" in report
    assert "soil chemistry" not in report.lower()            # excluded paper is not in the report
    assert "[P1] Ada Lovelace (2022). Human in the loop labelling at scale. https://doi.org/10.1/open" in report
    assert "Long-term studies — candidate" in report

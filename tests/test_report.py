from literature_agent.reporting.report import build_report
from literature_agent.storage import database as db


def test_empty_project_report_is_valid(conn, project_id):
    report = build_report(conn, project_id)
    assert report.startswith("# State of the art:")
    assert "No synthesis has been run yet." in report and "No candidate gaps recorded." in report


def test_report_never_invents_missing_metadata(conn, project_id, make_paper):
    pid = db.add_paper(conn, project_id, None, make_paper(doi=None, authors=[], year=None)).paper_id
    db.add_review(conn, project_id, pid, "include")
    report = build_report(conn, project_id)
    assert f"[P{pid}] Anonymous (n.d.)." in report and "https://doi.org/None" not in report
    assert "abstract only" in report

def test_report_distinguishes_text_availability(conn, project_id, make_paper):
    from literature_agent.fulltext import store as fulltext_store

    papers = [
        make_paper(
            source_id="W101",
            doi="10.1000/fulltext",
            title="Study with full text",
        ),
        make_paper(
            source_id="W102",
            doi="10.1000/abstract",
            title="Study with abstract only",
        ),
        make_paper(
            source_id="W103",
            doi="10.1000/notext",
            title="Study without available text",
            abstract=None,
        ),
    ]

    ids = []

    for paper in papers:
        pid = db.add_paper(conn, project_id, None, paper).paper_id
        db.add_review(conn, project_id, pid, "include")
        ids.append(pid)

    asset_id = fulltext_store.save_asset(
        conn,
        ids[0],
        access_status="open_access",
        download_status="downloaded",
        parse_status="parsed",
        n_pages=1,
    )

    fulltext_store.save_pages(
        conn, asset_id, ["Example full-text content."]
    )

    report = build_report(conn, project_id)

    assert "Included papers with parsed full text: 1" in report
    assert "Included papers with abstract only: 1" in report
    assert "Included papers without available text: 1" in report
    assert "1 included papers had only an abstract available." in report
    assert "1 included papers had neither an abstract nor parsed full text." in report

# Test that a parsed PDF does not imply that evidence
# has been extracted from its full text.
def test_report_uses_actual_evidence_basis(conn, project_id, make_paper):
    from literature_agent.fulltext import store as fulltext_store
    from literature_agent.evidence import store as evidence_store
    from literature_agent.evidence.extract import EvidenceItem

    pid = db.add_paper(
        conn, project_id, None, make_paper()
    ).paper_id

    db.add_review(conn, project_id, pid, "include")

    asset_id = fulltext_store.save_asset(
        conn,
        pid,
        access_status="open_access",
        download_status="downloaded",
        parse_status="parsed",
        n_pages=1,
    )

    fulltext_store.save_pages(
        conn, asset_id, ["Example full-text content."]
    )

    # A parsed PDF does not imply that evidence exists.
    report = build_report(conn, project_id)
    row = next(
        line for line in report.splitlines()
        if line.startswith(f"| P{pid} |")
    )
    assert row.endswith("| No verified evidence |")

    # Evidence was extracted from the abstract.
    evidence_store.replace_evidence(
        conn,
        project_id,
        pid,
        [
            EvidenceItem(
                "method",
                "Interactive labelling.",
                "interactive labelling with humans in the loop",
                None,
                "abstract",
                True,
            )
        ],
        provider="fake",
        model="fake-model",
        prompt_version="evidence-v1",
    )

    report = build_report(conn, project_id)
    row = next(
        line for line in report.splitlines()
        if line.startswith(f"| P{pid} |")
    )
    assert row.endswith("| abstract only |")

def test_report_warns_about_missing_evidence(conn, project_id):
    from literature_agent.evidence import store as evidence_store

    evidence_store.save_synthesis(
        conn,
        project_id,
        provider="fake",
        model="fake-model",
        prompt_version="synthesis-v1",
        n_evidence=3,
        truncated=False,
        status="ok",
        findings=[
            {
                "kind": "theme",
                "title": "Synthetic theme",
                "text": "A previously generated finding.",
                "supporting_ids": [901],
                "counter_ids": [],
            },
            {
                "kind": "gap",
                "title": "Synthetic gap",
                "text": "A previously generated gap.",
                "supporting_ids": [902],
                "counter_ids": [903],
            },
        ],
    )

    report = build_report(conn, project_id)

    assert "Evidence: None available" in report
    assert "Supporting evidence unavailable: E901" in report
    assert "Supporting evidence unavailable: E902" in report
    assert "Counter-evidence unavailable: E903" in report

def test_report_distinguishes_model_provenance(conn, project_id, make_paper):
    from literature_agent.evidence import store as evidence_store
    from literature_agent.evidence.extract import EvidenceItem

    pid = db.add_paper(
        conn, project_id, None, make_paper()
    ).paper_id

    db.add_review(conn, project_id, pid, "include")

    evidence_store.replace_evidence(
        conn,
        project_id,
        pid,
        [
            EvidenceItem(
                "method",
                "Interactive labelling.",
                "interactive labelling with humans in the loop",
                None,
                "abstract",
                True,
            )
        ],
        provider="ollama",
        model="llama3.1:8b",
        prompt_version="evidence-v1",
    )

    evidence_store.save_synthesis(
        conn,
        project_id,
        provider="groq",
        model="openai/gpt-oss-20b",
        prompt_version="synthesis-v1",
        n_evidence=1,
        truncated=False,
        status="ok",
        findings=[],
    )

    report = build_report(conn, project_id)

    assert (
        "Models associated with reported evidence: "
        "ollama/llama3.1:8b (evidence-v1)"
    ) in report

    assert (
        "Synthesis provider: "
        "groq/openai/gpt-oss-20b (synthesis-v1)."
    ) in report

    assert "Provider records do not constitute a complete audit" in report

    assert (
        "Titles, abstracts and full-text passages were sent"
        not in report
    )

# Test that unverified evidence items are excluded from the report
# but remain in the database.
def test_report_preserves_unverified_evidence(conn, project_id, make_paper):
    from literature_agent.evidence import store as evidence_store
    from literature_agent.evidence.extract import EvidenceItem

    pid = db.add_paper(
        conn, project_id, None, make_paper()
    ).paper_id

    db.add_review(conn, project_id, pid, "include")

    evidence_store.replace_evidence(
        conn,
        project_id,
        pid,
        [
            EvidenceItem(
                "result",
                "Unverified synthetic statement.",
                "Invented supporting quotation.",
                None,
                "abstract",
                False,
            )
        ],
        provider="fake",
        model="fake-model",
        prompt_version="evidence-v1",
    )

    report = build_report(conn, project_id)

    assert "Unverified evidence items in the project: 1." in report
    assert "These items remain stored in the database" in report
    assert "Unverified synthetic statement." not in report
    assert "Invented supporting quotation." not in report

    stored = evidence_store.evidence_for_project(
        conn, project_id, verified_only=False
    )

    assert len(stored) == 1
    assert not stored[0]["verified"]

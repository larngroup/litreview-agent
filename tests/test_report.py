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

"""Database access for evidence items and synthesis results."""

from __future__ import annotations

import json

from ..models import utc_now


def replace_evidence(conn, project_id: int, paper_id: int, items, *, provider: str, model: str,
                     prompt_version: str) -> None:
    """Store a paper's evidence, replacing earlier items of the same prompt version."""
    now = utc_now().isoformat()
    with conn:
        conn.execute("DELETE FROM evidence_items WHERE project_id = ? AND paper_id = ? AND prompt_version = ?",
                     (project_id, paper_id, prompt_version))
        conn.executemany(
            "INSERT INTO evidence_items (project_id, paper_id, category, statement, quote, page, basis, "
            "verified, provider, model, prompt_version, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [(project_id, paper_id, i.category, i.statement, i.quote, i.page, i.basis, int(i.verified),
              provider, model, prompt_version, now) for i in items])


def evidence_for_project(conn, project_id: int, verified_only: bool = True) -> list[dict]:
    sql = ("SELECT e.*, p.title AS paper_title, p.year AS paper_year, p.doi AS paper_doi "
           "FROM evidence_items e JOIN papers p ON p.id = e.paper_id WHERE e.project_id = ?")
    if verified_only:
        sql += " AND e.verified = 1"
    return [dict(r) for r in conn.execute(sql + " ORDER BY e.paper_id, e.id", (project_id,))]


def papers_with_evidence(conn, project_id: int, prompt_version: str) -> set[int]:
    rows = conn.execute("SELECT DISTINCT paper_id FROM evidence_items WHERE project_id = ? AND prompt_version = ?",
                        (project_id, prompt_version))
    return {r["paper_id"] for r in rows}


def save_synthesis(conn, project_id: int, *, provider: str, model: str, prompt_version: str,
                   n_evidence: int, truncated: bool, status: str, findings: list[dict],
                   error: str | None = None, raw_response: str | None = None) -> int:
    with conn:
        run_id = conn.execute(
            "INSERT INTO synthesis_runs (project_id, provider, model, prompt_version, n_evidence, truncated, "
            "status, error, raw_response, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (project_id, provider, model, prompt_version, n_evidence, int(truncated), status, error,
             raw_response, utc_now().isoformat())).lastrowid
        conn.executemany(
            "INSERT INTO synthesis_findings (run_id, kind, title, text, supporting_ids, counter_ids) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [(run_id, f["kind"], f["title"], f["text"], json.dumps(f["supporting_ids"]),
              json.dumps(f.get("counter_ids", []))) for f in findings])
    return run_id


def latest_synthesis(conn, project_id: int) -> tuple[dict | None, list[dict]]:
    run = conn.execute("SELECT * FROM synthesis_runs WHERE project_id = ? AND status = 'ok' "
                       "ORDER BY id DESC LIMIT 1", (project_id,)).fetchone()
    if run is None:
        return None, []
    findings = []
    for row in conn.execute("SELECT * FROM synthesis_findings WHERE run_id = ? ORDER BY id", (run["id"],)):
        data = dict(row)
        data["supporting_ids"] = json.loads(data["supporting_ids"])
        data["counter_ids"] = json.loads(data["counter_ids"])
        findings.append(data)
    return dict(run), findings


def review_finding(conn, finding_id: int, status: str, note: str = "") -> None:
    if status not in ("candidate", "accepted", "rejected", "needs_more_evidence"):
        raise ValueError("status must be candidate, accepted, rejected or needs_more_evidence")
    with conn:
        updated = conn.execute("UPDATE synthesis_findings SET status = ?, review_note = ?, reviewed_at = ? "
                               "WHERE id = ?", (status, note.strip(), utc_now().isoformat(), finding_id)).rowcount
    if not updated:
        raise ValueError(f"Finding {finding_id} not found.")

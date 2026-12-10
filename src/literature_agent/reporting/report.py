"""Build a Markdown state-of-the-art report from the database.

Everything in the report comes from stored records: bibliographic data from the
sources, decisions from the screening/review tables, evidence items with their
quotes, and synthesis findings with the evidence IDs they cite. The report never
asks a model to write new text, so it cannot introduce unsupported claims.
"""

from __future__ import annotations

from collections import Counter

from .. import __version__
from ..evidence import store as evidence_store
from ..evidence.extract import CATEGORIES
from ..fulltext.store import project_assets
from ..models import utc_now
from ..screening.evaluation import agreement_report
from ..screening.relevance import Criteria
from ..storage import database as db

CATEGORY_TITLES = {"objective": "Research objectives", "method": "Methods and models",
                   "dataset": "Datasets and samples", "metric": "Evaluation metrics",
                   "result": "Main results", "limitation": "Limitations",
                   "future_work": "Future research directions"}


def _cell(text: object) -> str:
    return str(text if text is not None else "").replace("|", "\\|").replace("\n", " ")


def _short_citation(paper: dict) -> str:
    authors = paper.get("authors") or []
    if not authors:
        who = "Anonymous"
    elif len(authors) == 1:
        who = authors[0].split()[-1]
    else:
        who = authors[0].split()[-1] + " et al."
    return f"{who} ({paper.get('year') or 'n.d.'})"


def _evidence_ref(item: dict) -> str:
    where = f", p. {item['page']}" if item.get("page") else ""
    basis = "full text" if item["basis"] == "full_text" else "abstract only"
    return f"[P{item['paper_id']}{where}; {basis}]"


def build_report(conn, project_id: int) -> str:
    project = db.require_project(conn, project_id)
    criteria = Criteria.from_project(project)
    papers = db.project_papers(conn, project_id, criteria.fingerprint())
    by_id = {p["id"]: p for p in papers}
    included = [p for p in papers if p["final_decision"] == "include"]
    runs = db.list_search_runs(conn, project_id)
    assets = {a["paper_id"]: a for a in project_assets(conn, project_id)}
    evidence = [e for e in evidence_store.evidence_for_project(conn, project_id, verified_only=True)
                if e["paper_id"] in {p["id"] for p in included}]
    unverified = [e for e in evidence_store.evidence_for_project(conn, project_id, verified_only=False)
                  if not e["verified"]]
    evidence_by_id = {e["id"]: e for e in evidence}
    synthesis_run, findings = evidence_store.latest_synthesis(conn, project_id)
    models = sorted({f"{p['screening']['provider']}/{p['screening']['model']} ({p['screening']['prompt_version']})"
                     for p in papers if p["screening"] and p["screening"]["model"]})
    external = any(p["screening"] and (p["screening"]["settings"] or {}).get("external") for p in papers)

    out: list[str] = []
    add = out.append
    add(f"# State of the art: {project['topic']}\n")
    add(f"*Generated {utc_now().isoformat()} by literature-agent {__version__} from project "
        f"“{project['name']}”. Every statement below is linked to a stored source record. "
        "Synthesis findings were proposed by a language model and are labelled with their human review "
        "status.*\n")

    add("## 1. Scope\n")
    add(f"- **Topic:** {project['topic']}")
    add(f"- **Research question:** {project['research_question'] or '(not specified)'}")
    add("- **Inclusion criteria:** " + ("; ".join(criteria.inclusion) or "(none)"))
    add("- **Exclusion criteria:** " + ("; ".join(criteria.exclusion) or "(none)") + "\n")

    add("## 2. Search methodology\n")
    add("| Run | Source | Query | Date (UTC) | Status | Retrieved | New |")
    add("|---|---|---|---|---|---|---|")
    for run in runs:
        add(f"| {run['id']} | {run['source']} | {_cell(run['query'])} | {run['started_at']} | {run['status']} | "
            f"{run['n_retrieved']} | {run['n_new']} |")
    add("\nRecords were deduplicated by DOI, source identifier and normalised title + year. "
        "The searches cover only the sources listed above and are **not an exhaustive survey** of the literature.\n")

    add("## 3. Screening\n")
    statuses = Counter((p["screening"] or {}).get("status", "not screened") for p in papers)
    finals = Counter(p["final_decision"] or "not reviewed" for p in papers)
    add(f"- Records retrieved (all runs): {sum(r['n_retrieved'] for r in runs)}")
    add(f"- Unique papers in the project: {len(papers)}")
    add(f"- Model screening (current criteria): {dict(statuses)}")
    add(f"- Human decisions: {dict(finals)}")
    add(f"- Models used: {', '.join(models) or 'none'}")
    agreement = agreement_report(papers)
    add(f"- Model/human agreement on {agreement['compared']} papers: {agreement['agreement']}; "
        f"recall of human 'include': {agreement['include_recall']}")
    add("\nModel screening used titles, abstracts and keywords only and is a preliminary filter. "
        "Inclusion in this report is based on **human** decisions.\n")
    
    add("## 4. Full-text access\n")
    access = Counter()
    for p in included:
        if (assets.get(p["id"]) or {}).get("parse_status") == "parsed":
            access["full_text"] += 1
        elif (p.get("abstract") or "").strip():
            access["abstract_only"] += 1
        else:
            access["no_text"] += 1

    add(f"- Included papers with parsed full text: {access['full_text']}")
    add(f"- Included papers with abstract only: {access['abstract_only']}")
    add(f"- Included papers without available text: {access['no_text']}")
    missing = [p for p in included if (assets.get(p["id"]) or {}).get("parse_status") != "parsed"]
    if missing:
        add("\n| Paper | Access status | Link |")
        add("|---|---|---|")
        for p in missing:
            asset = assets.get(p["id"]) or {}
            link = asset.get("landing_url") or (f"https://doi.org/{p['doi']}" if p["doi"] else "")
            add(f"| P{p['id']} {_cell(_short_citation(p))} | {asset.get('access_status', 'not attempted')} | {link} |")
    add("")

    add("## 5. Included studies\n")
    add("| ID | Study | Title | DOI | Verified evidence basis |")
    add("|---|---|---|---|---|")
    for p in included:
        bases = {
            e["basis"]
            for e in evidence
            if e["paper_id"] == p["id"]
        }

        if bases == {"full_text", "abstract"}:
            basis = "full text and abstract"
        elif "full_text" in bases:
            basis = "full text"
        elif "abstract" in bases:
            basis = "abstract only"
        else:
            basis = "No verified evidence"
        doi = f"[{p['doi']}](https://doi.org/{p['doi']})" if p["doi"] else "—"
        add(f"| P{p['id']} | {_cell(_short_citation(p))} | {_cell(p['title'] or '(no title)')} | {doi} | {basis} |")
    add("")

    add("## 6. Evidence tables\n")
    add("Only evidence items whose quote was found verbatim in the source text are shown.\n")
    for category in CATEGORIES:
        rows = [e for e in evidence if e["category"] == category]
        if not rows:
            continue
        add(f"### {CATEGORY_TITLES[category]}\n")
        add("| Evidence | Statement | Supporting quote | Source |")
        add("|---|---|---|---|")
        for e in rows:
            add(f"| E{e['id']} | {_cell(e['statement'])} | “{_cell(e['quote'])}” | {_evidence_ref(e)} |")
        add("")

    add("## 7. Synthesis\n")
    if not synthesis_run:
        add("No synthesis has been run yet.\n")
    else:
        add(f"*Proposed by {synthesis_run['provider']}/{synthesis_run['model']} "
            f"({synthesis_run['prompt_version']}) from {synthesis_run['n_evidence']} verified evidence items"
            + ("; NOTE: not all evidence fitted in the model input" if synthesis_run["truncated"] else "") + ".*\n")
        for kind, heading in (("theme", "Themes"), ("comparison", "Comparisons"),
                              ("contradiction", "Contradictions and disagreements")):
            items = [f for f in findings if f["kind"] == kind and f["status"] != "rejected"]
            if not items:
                continue
            add(f"### {heading}\n")
            for f in items:
                refs = ", ".join(
                    f"E{i} {_evidence_ref(evidence_by_id[i])}"
                    for i in f["supporting_ids"]
                    if i in evidence_by_id
                )

                missing_refs = [
                    f"E{i}" for i in f["supporting_ids"]
                    if i not in evidence_by_id
                ]

                add(f"- **{f['title']}** ({f['status']}). "
                    f"{f['text']} Evidence: {refs or 'None available'}")

                if missing_refs:
                    add(f"  - **Warning:** Supporting evidence unavailable: "
                        f"{', '.join(missing_refs)}. Finding requires revalidation.")
            add("")

    add("## 8. Candidate research gaps\n")
    add("A gap listed here means the *retrieved and analysed corpus* does not address the question. "
        "It is **not** a claim that no study exists anywhere. Status shows whether a human has checked it.\n")
    gaps = [f for f in findings if f["kind"] == "gap" and f["status"] != "rejected"]
    for f in gaps:
        add(f"### {f['title']} — {f['status']}\n")
        add(f["text"] + "\n")
        for label, ids in (
            ("Supporting evidence", f["supporting_ids"]),
            ("Counter-evidence", f["counter_ids"]),
        ):
            refs = [i for i in ids if i in evidence_by_id]

            missing_refs = [
                f"E{i}" for i in ids
                if i not in evidence_by_id
            ]

            if refs or missing_refs:
                add(f"*{label}:*")

                for i in refs:
                    e = evidence_by_id[i]
                    add(f"- E{i} {_evidence_ref(e)}: "
                        f"{e['statement']} — “{e['quote']}”")

                if missing_refs:
                    add(f"- **Warning:** {label} unavailable: "
                        f"{', '.join(missing_refs)}. Finding requires revalidation.")
        if f["review_note"]:
            add(f"\n*Reviewer note:* {f['review_note']}")
        add("")
    if not gaps:
        add("No candidate gaps recorded.\n")

    add("## 9. Limitations of this review\n")
    add(f"- Sources searched: {', '.join(sorted({r['source'] for r in runs})) or 'none'}; other databases were not searched.")
    add(f"- {access['abstract_only']} included papers had only an abstract available.")
    add(f"- {access['no_text']} included papers had neither an abstract nor parsed full text.")
    add(f"- Unverified evidence items in the project: {len(unverified)}. "
        "These items remain stored in the database but are excluded "
        "from synthesis and the report's evidence tables.")
    add("- Screening suggestions, evidence extraction and synthesis were produced by a language model; "
        "decisions and accepted findings were reviewed by a human as indicated.")
    if external:
        add("- An external model provider was used for screening.")

    extraction_models = sorted({
        f"{e['provider']}/{e['model']} ({e['prompt_version']})"
        for e in evidence
    })

    add(f"- Models associated with reported evidence: "
        f"{', '.join(extraction_models) or 'none'}")

    if synthesis_run:
        add(f"- Synthesis provider: "
            f"{synthesis_run['provider']}/{synthesis_run['model']} "
            f"({synthesis_run['prompt_version']}).")
    else:
        add("- No completed synthesis recorded.")

    add("- Provider records do not constitute a complete audit "
        "of externally transmitted data.")
    add("")

    add("## References\n")
    add("Generated from stored metadata only; fields missing in the sources are omitted.\n")
    for p in sorted(included, key=lambda x: (_short_citation(x), x["id"])):
        authors = ", ".join(p["authors"]) if p["authors"] else "Anonymous"
        doi = f" https://doi.org/{p['doi']}" if p["doi"] else ""
        add(f"- [P{p['id']}] {authors} ({p['year'] or 'n.d.'}). {p['title'] or '(no title)'}.{doi}")
    return "\n".join(out) + "\n"

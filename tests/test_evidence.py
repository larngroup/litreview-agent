import json

from literature_agent import pipeline
from literature_agent.evidence import store as evidence_store
from literature_agent.evidence.extract import EXTRACTION_SCHEMA, chunk_pages, extract_evidence, verify_quote
from literature_agent.fulltext import store as fulltext_store
from literature_agent.storage import database as db
from tests.conftest import FakeProvider

PAGES = [{"page_number": 1, "text": "We study human-in-the-loop labelling for medical images."},
         {"page_number": 2, "text": "Limitations: the study had only twelve participants from one hospital."}]


def items(*entries):
    return json.dumps({"items": [dict(zip(("category", "statement", "quote", "page"), e)) for e in entries]})


def test_schema_is_strict_at_every_level():
    item_schema = EXTRACTION_SCHEMA["$defs"]["ExtractedItem"]
    assert item_schema["additionalProperties"] is False and "page" in item_schema["required"]


def test_verify_quote_corrects_page_and_rejects_inventions():
    assert verify_quote("only twelve participants", 1, PAGES) == (True, 2)
    assert verify_quote("ONLY   twelve participants", 2, PAGES) == (True, 2)
    assert verify_quote("fifty participants from three countries", 2, PAGES) == (False, 2)
    assert verify_quote("short", 1, PAGES)[0] is False


def test_chunk_pages_keeps_page_numbers():
    pages = [{"page_number": n, "text": "x" * 6000} for n in range(1, 5)]
    chunks = chunk_pages(pages, max_chars=12_000)
    assert [[p["page_number"] for p in c] for c in chunks] == [[1, 2], [3, 4]]
    long = chunk_pages([{"page_number": 7, "text": "y" * 25_000}], max_chars=10_000)
    assert [len(c) for c in long] == [1, 1, 1] and all(c[0]["page_number"] == 7 for c in long)


def test_extract_from_full_text_marks_unverified():
    provider = FakeProvider([items(
        ("limitation", "Small single-site sample.", "only twelve participants from one hospital", 2),
        ("result", "Accuracy improved by 20%.", "accuracy improved by 20 percent", 1))])
    found, errors = extract_evidence("T", pages=PAGES, abstract="", provider=provider)
    assert errors == []
    assert [(i.category, i.verified, i.page, i.basis) for i in found] == [
        ("limitation", True, 2, "full_text"), ("result", False, 1, "full_text")]
    assert "[Page 2]" in provider.calls[0]["user"]


def test_extract_from_abstract_and_from_nothing():
    provider = FakeProvider([items(("objective", "Study HITL.", "we study human-in-the-loop labelling", None))])
    found, _ = extract_evidence("T", pages=[], abstract="We study human-in-the-loop labelling.", provider=provider)
    assert found[0].basis == "abstract" and found[0].verified and found[0].page is None
    assert extract_evidence("T", pages=[], abstract="", provider=FakeProvider([]))[0] == []


def test_invalid_output_is_reported_not_raised():
    found, errors = extract_evidence("T", pages=PAGES, abstract="", provider=FakeProvider(["nonsense"]))
    assert found == [] and errors


def test_run_extraction_pipeline(conn, project_id, make_paper):
    pid = db.add_paper(conn, project_id, None, make_paper()).paper_id
    db.add_review(conn, project_id, pid, "include")
    asset_id = fulltext_store.save_asset(conn, pid, access_status="open_access", download_status="downloaded",
                                         parse_status="parsed")
    fulltext_store.save_pages(conn, asset_id, [p["text"] for p in PAGES])
    provider = FakeProvider([items(("limitation", "Small sample.", "only twelve participants", 1))])
    counts = pipeline.run_extraction(conn, project_id, provider)
    assert counts["papers"] == 1 and counts["verified"] == 1
    stored = evidence_store.evidence_for_project(conn, project_id)
    assert stored[0]["page"] == 2 and stored[0]["basis"] == "full_text"
    assert pipeline.run_extraction(conn, project_id, FakeProvider([])) == {}       # already done

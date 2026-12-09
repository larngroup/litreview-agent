"""Smoke tests for the web interface using Streamlit's built-in AppTest (no browser)."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from literature_agent.storage import database as db  # noqa: E402

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "web.db"
    monkeypatch.setenv("LITAGENT_DB_PATH", str(path))
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    return path


def test_empty_database_asks_for_a_project(db_path):
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert any("Create a project" in info.value for info in at.info)


def test_project_page_renders_and_saves_criteria(db_path, make_paper):
    conn = db.connect(db_path)
    pid = db.create_project(conn, "demo", "human in the loop")
    paper_id = db.add_paper(conn, pid, None, make_paper()).paper_id
    conn.close()

    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert at.title[0].value == "demo"
    assert [m.value for m in at.metric][:1] == ["1"]

    criteria_form_inclusion = next(t for t in at.text_area if t.label.startswith("Inclusion"))
    criteria_form_inclusion.set_value("empirical study\nhuman participants")
    next(b for b in at.button if b.label == "Save criteria").click()
    at.run()
    assert not at.exception
    check = db.connect(db_path)
    assert db.get_project(check, "demo")["inclusion_criteria"] == ["empirical study", "human participants"]

    radio = next(r for r in at.radio if r.label == "Your decision")
    radio.set_value("include")
    next(b for b in at.button if b.label == "Save decision").click()
    at.run()
    assert not at.exception
    assert db.latest_reviews(check, pid)[paper_id]["decision"] == "include"

"""Tests against the REAL services. Skipped by default; run with:  pytest -m live

They check our assumptions about the APIs using well-known papers. Run them
before a release and whenever a provider announces API changes.
"""

import os

import pytest

from literature_agent.config import load_settings
from literature_agent.discovery import make_source
from literature_agent.providers import get_provider
from literature_agent.screening.relevance import Criteria, screen_paper

pytestmark = pytest.mark.live
KNOWN_DOI = "10.1109/cvpr.2016.90"   # He et al., "Deep Residual Learning for Image Recognition"


@pytest.fixture(scope="module")
def settings():
    return load_settings()


def test_openalex_finds_known_paper(settings):
    papers = make_source("openalex", settings).search("deep residual learning for image recognition", limit=10)
    assert any(p.doi == KNOWN_DOI for p in papers)


def test_crossref_finds_known_paper(settings):
    papers = make_source("crossref", settings).search("deep residual learning for image recognition He Zhang", limit=20)
    assert any(p.doi == KNOWN_DOI for p in papers)


@pytest.mark.skipif(not os.environ.get("GROQ_API_KEY") and os.environ.get("LLM_PROVIDER", "groq") == "groq",
                    reason="no LLM configured")
def test_llm_returns_valid_screening(settings):
    from literature_agent.models import Paper

    paper = Paper(source="test", title="Deep Residual Learning for Image Recognition", year=2016,
                  abstract="Deeper neural networks are more difficult to train. We present a residual learning "
                           "framework to ease the training of networks that are substantially deeper.")
    result = screen_paper(paper, Criteria(topic="image classification with deep neural networks"),
                          get_provider(settings))
    assert result.status == "ok" and result.decision == "include"

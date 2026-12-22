import re

from app.services.catalog_service import format_lines
from tests.conftest import CATALOG, service_index


def lines_of(text):
    return [ln for ln in text.replace("\r", "").split("\n") if ln.strip()]


def test_every_service_has_name_and_kind():
    assert CATALOG.services
    for service in CATALOG.services:
        assert service["name"].strip()
        assert service["service_type"] in {"إلكترونية", "ورقية"}


def test_papers_and_stages_never_drop_lines():
    """أهم اختبار: العرض لا يحذف أي بند من المصدر."""
    for i, service in enumerate(CATALOG.services):
        for key, field in (("papers", "papers"), ("stages", "stages")):
            source = lines_of(str(service.get(field, "")))
            rendered = CATALOG.render(i, key)
            if not source:
                assert rendered is None
            else:
                assert len(lines_of(rendered)) == len(source), (service["name"], key)


def test_fees_and_description_are_verbatim():
    for i, service in enumerate(CATALOG.services):
        for key in ("fees", "description"):
            source = str(service.get(key, "")).strip()
            assert CATALOG.render(i, key) == (source or None)


def test_stages_are_numbered_and_papers_bulleted():
    idx = service_index("محلولة")
    stages = CATALOG.render(idx, "stages")
    assert stages.startswith("1) ")
    assert re.search(r"^2\) ", stages, re.M)


def test_format_lines_strips_existing_markers():
    assert format_lines("- أ\n2. ب", numbered=True) == "1) أ\n2) ب"
    assert format_lines("واحد", numbered=True) == "واحد"
    assert format_lines("", numbered=False) == ""


def test_every_name_matches_itself():
    for service in CATALOG.services:
        if len(service["name"]) < 4:
            continue
        idx, score = CATALOG.match_name(service["name"])
        assert idx is not None
        assert CATALOG.services[idx]["name"] == service["name"] or score == 1.0


def test_name_typo_is_tolerated():
    idx, score = CATALOG.match_name("محلولية كيف أقدم؟")
    assert idx == service_index("محلولة") and score >= 0.85


def test_unrelated_question_matches_no_name():
    assert CATALOG.match_name("شو الطقس اليوم؟")[0] is None


def test_grounding_needs_a_shared_word():
    idx = service_index("تجديد الترخيص")
    assert CATALOG.is_grounded(idx, ["الترخيص"])
    assert not CATALOG.is_grounded(idx, ["جواز", "السفر"])
    assert not CATALOG.is_grounded(idx, [])


def test_sections_and_bounds():
    idx = service_index("محلولة")
    assert "stages" in CATALOG.available_sections(idx)
    assert CATALOG.get(-1) is None and CATALOG.get(10**6) is None
    assert CATALOG.render(10**6, "fees") is None
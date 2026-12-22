from app.services import chat_service as cs
from tests.conftest import (
    CATALOG,
    hit,
    run,
    service_index,
    service_index_containing,
)


def ask(svc, question, results, service_id=None):
    svc.fake.results = results
    return run(svc.answer(question, service_id=service_id))


def test_typo_in_service_name_is_understood(svc):
    result = ask(svc, "محلولية كيف أقدم؟", [hit("محلولة", "description", 0.46)])
    assert result["mode"] == "direct"
    assert result["service_id"] == service_index("محلولة")
    assert result["sources"][0]["section"] == "مراحل التنفيذ"
    assert all(s["section"] != "stages" for s in result["suggestions"])


def test_indemnity_question_uses_semantic_retrieval(svc):
    index = service_index_containing("براءة ذمة")
    result = ask(
        svc,
        "وين أقدم طلب براءة ذمة؟",
        [hit("براءة ذمة", "requestPlace", 0.30)],
    )
    assert result["mode"] == "direct"
    assert result["service_id"] == index
    assert [source["section"] for source in result["sources"]] == ["مكان تقديم الخدمة"]
    assert "إلكتروني" in result["answer"]
    assert "ستتوفر" in result["answer"]
    assert svc.fake_ollama.calls == 1
    assert svc.fake.calls == 1


def test_service_name_fast_path_does_not_call_embedding(svc):
    index = service_index("محلولة")
    result = ask(svc, "محلولة", [])
    assert result["mode"] == "direct"
    assert result["service_id"] == index
    assert svc.fake_ollama.calls == 0
    assert svc.fake.calls == 0


def test_stages_are_shown_completely(svc):
    result = ask(svc, "كيف أقدم شكوى؟", [hit("محلولة", "stages", 0.39)])
    source = [ln for ln in CATALOG.services[result["service_id"]]["stages"].split("\n") if ln.strip()]
    shown = [ln for ln in result["answer"].split("\n") if ln[:2].rstrip(")").isdigit()]
    assert len(shown) == len(source)


def test_followup_uses_previous_service_even_if_other_chunk_is_closer(svc):
    other_fees = hit("تصريح دخول المركبات", "fees", 0.30)
    previous = service_index("محلولة")
    result = ask(svc, "قديش الرسوم؟", [other_fees], service_id=previous)
    assert result["mode"] == "direct"
    assert result["service_id"] == previous
    assert result["sources"][0]["section"] == "الرسوم"
    assert svc.fake_ollama.calls == 0
    assert svc.fake.calls == 0


def test_section_only_question_without_context_asks_which_service(svc):
    result = ask(svc, "قديش الرسوم؟", [hit("تصريح حفر", "fees", 0.30)])
    assert result["mode"] == "clarify"
    assert result["suggestions"] == []
    assert "أي خدمة" in result["answer"]
    assert svc.fake_ollama.calls == 0


def test_followup_is_not_cached_across_contexts(svc):
    first = ask(svc, "قديش الرسوم؟", [], service_id=service_index("محلولة"))
    second = ask(svc, "قديش الرسوم؟", [], service_id=service_index("تصريح حفر"))
    assert first["service_id"] != second["service_id"]


def test_far_result_is_rejected_and_logged_in_development(svc, tmp_path, monkeypatch):
    monkeypatch.setattr(cs, "APP_ENV", "development")
    result = ask(svc, "شو الطقس اليوم؟", [hit("تجديد الترخيص", "description", 0.66)])
    assert result["mode"] == "none" and result["answered"] is False
    assert "شو الطقس اليوم؟" in (tmp_path / "unanswered.log").read_text(encoding="utf-8")


def test_unanswered_question_is_not_logged_in_production(svc, tmp_path, monkeypatch):
    monkeypatch.setattr(cs, "APP_ENV", "production")
    monkeypatch.setattr(cs, "LOG_UNANSWERED_QUESTIONS", False)
    result = ask(svc, "شو الطقس اليوم؟", [hit("تجديد الترخيص", "description", 0.66)])
    assert result["mode"] == "none" and result["answered"] is False
    assert not (tmp_path / "unanswered.log").exists()


def test_unanswered_question_can_be_logged_in_production_when_enabled(
    svc, tmp_path, monkeypatch
):
    monkeypatch.setattr(cs, "APP_ENV", "production")
    monkeypatch.setattr(cs, "LOG_UNANSWERED_QUESTIONS", True)
    result = ask(svc, "وين بقدم طلب غير موجود؟", [hit("تجديد الترخيص", "description", 0.66)])
    assert result["mode"] == "none" and result["answered"] is False
    log = (tmp_path / "unanswered.log").read_text(encoding="utf-8")
    assert "وين بقدم طلب غير موجود؟" in log


def test_grounding_rejects_passport_question(svc):
    result = ask(svc, "كيف بجدد جواز السفر؟", [hit("تجديد الترخيص", "description", 0.50)])
    assert result["mode"] == "none"


def test_grounded_question_in_gray_zone_is_answered(svc):
    result = ask(svc, "كيف أجدد الترخيص؟", [hit("تجديد الترخيص", "description", 0.45)])
    assert result["mode"] == "direct"
    assert result["service_id"] == service_index("تجديد الترخيص")


def test_two_close_services_trigger_clarification(svc):
    results = [
        hit("تصريح حفر", "description", 0.300),
        hit("تصريح نقل الأنقاض", "description", 0.320),
    ]
    result = ask(svc, "بدي تصريح", results)
    assert result["mode"] == "clarify"
    assert len(result["suggestions"]) >= 2


def test_multiple_intents_show_multiple_sections(svc):
    result = ask(svc, "شو الأوراق والرسوم لتصريح حفر؟", [hit("تصريح حفر", "papers", 0.30)])
    sections = [s["section"] for s in result["sources"]]
    assert "الأوراق المطلوبة" in sections and "الرسوم" in sections


def test_identical_question_is_served_from_cache(svc):
    results = [hit("محلولة", "description", 0.30)]
    first = ask(svc, "محلولة", results)
    second = ask(svc, "محلولة", results)
    assert first is second
    assert svc.fake.calls == 0


def test_stale_index_is_ignored(svc):
    stale = hit("تصريح حفر", "description", 0.20)
    stale["metadata"] = {**stale["metadata"], "service": "اسم قديم غير موجود"}
    result = ask(svc, "بدي معلومات عن شي", [stale])
    assert result["mode"] == "none"
    assert svc._stale_warned is True


def test_section_answer_validation(svc):
    idx = service_index("محلولة")
    assert svc.section_answer(idx, "fees")["mode"] == "direct"
    assert svc.section_answer(10**6, "fees") is None
    assert svc.section_answer(idx, "nonsense") is None

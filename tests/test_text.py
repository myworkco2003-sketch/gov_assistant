import pytest

from app.core.text import content_words, detect_intents, normalize_ar


def intents(q):
    return detect_intents(normalize_ar(q))


def words(q):
    return content_words(normalize_ar(q))


def test_normalize_unifies_letters_and_removes_diacritics():
    assert normalize_ar("فضّ الختم") == "فض الختم"
    assert normalize_ar("محلولة") == "محلوله"
    assert normalize_ar("أقدِّم إلى؟") == "اقدم الي"


@pytest.mark.parametrize(
    "question, expected",
    [
        ("كم رسوم تصريح حفر؟", "fees"),
        ("شو الأوراق المطلوبة؟", "papers"),
        ("كيف أقدم شكوى؟", "stages"),
        ("وين أقدم الطلب؟", "place"),
        ("رابط الخدمة؟", "link"),
        ("شو هي محلولة؟", "description"),
    ],
)
def test_intent_detected(question, expected):
    assert expected in intents(question)


def test_where_to_apply_is_place_not_stages():
    found = intents("وين أقدم طلب براءة ذمة؟")
    assert found == ["place"]


def test_how_to_apply_remains_stages():
    found = intents("كيف أقدم شكوى؟")
    assert found == ["stages"]


def test_word_boundaries_prevent_false_matches():
    assert "fees" not in intents("شو المرسوم 66")


def test_description_dropped_when_other_intent_present():
    found = intents("شو هي الأوراق المطلوبة؟")
    assert "papers" in found and "description" not in found


@pytest.mark.parametrize("question", ["قديش الرسوم؟", "وكم الرسوم؟", "والأوراق؟"])
def test_section_only_questions_have_no_content_words(question):
    assert words(question) == []


def test_content_words_keep_the_topic():
    assert words("كم رسوم تصريح حفر؟") == ["تصريح", "حفر"]
    assert "الختم" in words("شو الأوراق المطلوبة لفض الختم عن مخالفة بناء؟")

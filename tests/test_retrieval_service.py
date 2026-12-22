import pytest

from app.services.retrieval_service import RetrievalService


def test_bm25_prefers_chunks_containing_service_terms():
    service = RetrievalService.__new__(RetrievalService)
    corpus = {
        "target": {
            "document": "اسم الخدمة: طلب براءة ذمة دائرة التحقق والجباية القسم مكان تقديم الطلب",
            "metadata": {},
        },
        "other": {
            "document": "اسم الخدمة: تجديد رخصة بناء القسم الرسوم",
            "metadata": {},
        },
    }

    scores = service._bm25_scores("وين أقدم طلب براءة ذمة؟", corpus)

    assert scores["target"] > 0
    assert scores["target"] > scores.get("other", 0)


def test_cosine_distance_returns_zero_for_identical_vectors():
    assert RetrievalService._cosine_distance([1.0, 0.0], [1.0, 0.0]) == pytest.approx(0.0)


def test_cosine_distance_returns_one_for_orthogonal_vectors():
    assert RetrievalService._cosine_distance([1.0, 0.0], [0.0, 1.0]) == pytest.approx(1.0)


def test_cosine_distance_rejects_mismatched_dimensions():
    with pytest.raises(ValueError, match="different dimensions"):
        RetrievalService._cosine_distance([1.0], [1.0, 0.0])

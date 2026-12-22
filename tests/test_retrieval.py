from app.services.retrieval_service import RetrievalService


def test_bm25_rewards_exact_arabic_terms():
    service = RetrievalService.__new__(RetrievalService)
    corpus = {
        "permit": {"document": "اسم الخدمة تصريح حفر الأوراق المطلوبة", "metadata": {}},
        "passport": {"document": "اسم الخدمة تجديد جواز السفر", "metadata": {}},
    }
    scores = service._bm25_scores("رسوم تصريح حفر", corpus)
    assert scores["permit"] > 0
    assert "passport" not in scores


def test_cosine_distance_is_zero_for_identical_vectors():
    assert RetrievalService._cosine_distance([1.0, 0.0], [1.0, 0.0]) == 0.0


def test_cosine_distance_handles_zero_vector():
    assert RetrievalService._cosine_distance([0.0, 0.0], [1.0, 0.0]) == 1.0

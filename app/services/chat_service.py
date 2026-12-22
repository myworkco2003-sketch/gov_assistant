import json
import logging
from datetime import datetime

from app.core.config import (
    AMBIGUITY_MARGIN,
    APP_DEBUG,
    CACHE_MAX_ITEMS,
    CACHE_TTL_SECONDS,
    CONTACT_TEXT,
    GROUNDING_DISTANCE,
    MAX_DISTANCE,
    SEARCH_K,
    UNANSWERED_LOG,
)
from app.core.text import content_words, detect_intents, normalize_ar
from app.services.cache import TTLCache
from app.services.catalog_service import (
    FIELD_TO_SECTION,
    SECTION_LABELS,
    CatalogService,
)
from app.services.ollama_service import OllamaService
from app.services.retrieval_service import RetrievalService


logger = logging.getLogger(__name__)


def record_index(metadata: dict) -> int | None:
    """رقم السجل في ملف الخدمات، مأخوذ من record_key مثل record-0007-abcd."""
    try:
        return int(str(metadata.get("record_key", "")).split("-")[1])
    except (IndexError, ValueError):
        return None


class ChatService:
    def __init__(self, ollama=None, retrieval=None, catalog=None):
        # الاعتماديات قابلة للتبديل (الاختبارات تمرّر نسخًا وهمية)
        self.ollama = ollama or OllamaService()
        self.retrieval = retrieval or RetrievalService()
        self.catalog = catalog or CatalogService()
        self.cache = TTLCache(CACHE_MAX_ITEMS, CACHE_TTL_SECONDS)
        self._stale_warned = False

        # فحص مبكر: يفشل التشغيل فورًا إذا الفهرس غير مبني (بدل الفشل عند أول سؤال)
        total = self.retrieval.count()
        logger.info(
            "تم تحميل %d خدمة و%d قطعة مفهرسة.",
            len(self.catalog.services),
            total,
        )

    # ------------------------------------------------------------------
    # واجهات القائمة (بدون بحث وبدون Ollama)
    # ------------------------------------------------------------------
    def list_services(self) -> list[dict]:
        return self.catalog.list_services()

    def section_answer(self, service_id: int, section: str) -> dict | None:
        if self.catalog.get(service_id) is None or section not in SECTION_LABELS:
            return None
        return self._build_direct(service_id, [section])

    # ------------------------------------------------------------------
    # الرد على سؤال حر
    # ------------------------------------------------------------------
    async def answer(
        self,
        message: str,
        service_id: int | None = None,
    ) -> dict:
        key = normalize_ar(message)

        cached = self.cache.get(key)
        if cached is not None:
            if cached["mode"] == "none":
                self._log_unanswered(message)
            return cached

        embeddings = await self.ollama.embed([message])
        if not embeddings:
            raise RuntimeError("لم يتم إنشاء embedding للسؤال.")

        found = self.retrieval.search(embeddings[0], top_k=SEARCH_K)
        ranked = self._rank_services(found)

        best_idx, best_item = ranked[0] if ranked else (None, None)
        best_distance = best_item["distance"] if best_item else None

        intents = detect_intents(key)
        words = content_words(key)
        name_idx, _ = self.catalog.match_name(message)
        used_context = False
        chosen = None

        if name_idx is not None:
            # المواطن ذكر اسم الخدمة (حتى مع خطأ إملائي بسيط)
            chosen = name_idx
        elif intents and not words:
            # سؤال عن قسم فقط (قديش الرسوم؟): الخدمة من الرد السابق
            if self.catalog.get(service_id) is not None:
                chosen, used_context = service_id, True
            else:
                return self._ask_service()
        elif best_idx is not None and best_distance <= MAX_DISTANCE:
            # مسافة بعيدة نسبيًا: نشترط وجود كلمة مشتركة مع الخدمة
            if best_distance > GROUNDING_DISTANCE and not self.catalog.is_grounded(best_idx, words):
                chosen = None
            else:
                chosen = best_idx
                if (
                    len(ranked) > 1
                    and ranked[1][1]["distance"] - best_distance < AMBIGUITY_MARGIN
                ):
                    return self._with_debug(
                        self._clarify(ranked, intents, best_distance),
                        best_distance, best_idx, name_idx, intents, used_context,
                    )

        if chosen is None:
            self._log_unanswered(message)
            result = {
                "answer": (
                    "عذراً، لم أجد معلومات موثوقة كافية للإجابة عن سؤالك.\n"
                    f"{CONTACT_TEXT}"
                ),
                "sources": [],
                "suggestions": [],
                "service_id": None,
                "mode": "none",
                "answered": False,
            }
            self.cache.set(key, result)
            return self._with_debug(result, best_distance, best_idx, name_idx, intents, used_context)

        if intents:
            sections = intents[:3]
        elif chosen == best_idx and best_item is not None:
            field = best_item["metadata"].get("field", "")
            sections = [FIELD_TO_SECTION.get(field, "description")]
        else:
            sections = ["description"]

        result = self._build_direct(chosen, sections)

        if not used_context:
            self.cache.set(key, result)

        return self._with_debug(result, best_distance, best_idx, name_idx, intents, used_context)

    # ------------------------------------------------------------------
    # أدوات داخلية
    # ------------------------------------------------------------------
    def _rank_services(self, found: list[dict]) -> list[tuple[int, dict]]:
        """أفضل نتيجة لكل خدمة، مرتبة من الأقرب للأبعد."""
        best: dict[int, dict] = {}

        for item in found:
            if not item["document"]:
                continue

            metadata = item["metadata"]
            idx = record_index(metadata)
            service = self.catalog.get(idx)

            # حماية: إذا اختلف اسم الخدمة بين الفهرس والملف فالفهرس قديم
            if service is None or service["name"] != metadata.get("service"):
                if not self._stale_warned:
                    logger.error(
                        "الفهرس لا يطابق ملف الخدمات. أعد بناء الفهرس: "
                        "python -m scripts.rebuild_index"
                    )
                    self._stale_warned = True
                continue

            if idx not in best or item["distance"] < best[idx]["distance"]:
                best[idx] = item

        return sorted(best.items(), key=lambda pair: pair[1]["distance"])

    def _build_direct(self, idx: int, sections: list[str]) -> dict:
        service = self.catalog.get(idx)
        parts = [f"**{service['name']}** ({service['service_type']})"]
        sources = []

        for key in sections:
            label = SECTION_LABELS[key]
            text = self.catalog.render(idx, key)
            parts.append(f"**{label}:**\n{text or 'غير مذكور في دليل الخدمة.'}")
            sources.append(
                {
                    "service": service["name"],
                    "kind": service["service_type"],
                    "section": label,
                }
            )

        suggestions = [
            {"label": SECTION_LABELS[k], "service_id": idx, "section": k}
            for k in self.catalog.available_sections(idx)
            if k not in sections
        ]

        return {
            "answer": "\n\n".join(parts),
            "sources": sources,
            "suggestions": suggestions,
            "service_id": idx,
            "mode": "direct",
            "answered": True,
        }


    def _ask_service(self) -> dict:
        return {
            "answer": "عن أي خدمة تسأل؟ اختر خدمة من القائمة أو اكتب اسمها.",
            "sources": [],
            "suggestions": [],
            "service_id": None,
            "mode": "clarify",
            "answered": True,
        }
    
    def _clarify(self, ranked, intents, best_distance) -> dict:
        section = intents[0] if intents else "description"
        options = [
            (idx, item)
            for idx, item in ranked
            if item["distance"] - best_distance <= 0.10
        ][:4]

        suggestions = []
        for idx, _ in options:
            service = self.catalog.get(idx)
            suggestions.append(
                {
                    "label": f"{service['name']} ({service['service_type']})",
                    "service_id": idx,
                    "section": section,
                }
            )

        return {
            "answer": "سؤالك قد ينطبق على أكثر من خدمة. أي منها تقصد؟",
            "sources": [],
            "suggestions": suggestions,
            "service_id": None,
            "mode": "clarify",
            "answered": True,
        }

    def _with_debug(self, result, best_distance, best_idx, name_idx, intents, used_context):
        if not APP_DEBUG:
            return result
        best_service = self.catalog.get(best_idx)
        return {
            **result,
            "debug": {
                "best_distance": best_distance,
                "best_service": best_service["name"] if best_service else None,
                "name_match": name_idx,
                "intents": intents,
                "used_context": used_context,
            },
        }

    def _log_unanswered(self, message: str):
        try:
            UNANSWERED_LOG.parent.mkdir(parents=True, exist_ok=True)
            with UNANSWERED_LOG.open("a", encoding="utf-8") as file:
                file.write(
                    json.dumps(
                        {
                            "timestamp": datetime.now().isoformat(),
                            "question": message,
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
        except OSError:
            logger.exception("Failed to log unanswered question.")

    async def close(self):
        await self.ollama.close()
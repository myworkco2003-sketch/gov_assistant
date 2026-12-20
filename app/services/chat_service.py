
import json
import logging
import re
from datetime import datetime
from pathlib import Path

from app.core.config import (
    MAX_DISTANCE,
    SRC_MARGIN,
    UNANSWERED_LOG,
    CONTACT_TEXT,
)
from app.core.prompts import SYSTEM_PROMPT, CONTEXT_TEMPLATE
from app.services.ollama_service import OllamaService
from app.services.retrieval_service import RetrievalService


logger = logging.getLogger(__name__)


class ChatService:
    def __init__(self):
        self.ollama = OllamaService()
        self.retrieval = RetrievalService()

    async def answer(
        self,
        message: str,
        history: list[dict] | None = None,
    ) -> dict:
        history = history or []

        # 1. تحويل السؤال إلى embedding
        embeddings = await self.ollama.embed([message])

        if not embeddings:
            raise RuntimeError("لم يتم إنشاء embedding للسؤال.")

        # 2. البحث في قاعدة المعرفة
        results = self.retrieval.search(embeddings[0])

        # 3. استبعاد النتائج البعيدة
        results = [
            item
            for item in results
            if item["distance"] <= MAX_DISTANCE
            and item["document"]
        ]

        if not results:
            self._log_unanswered(message)

            return {
                "answer": (
                    "عذراً، لم أجد معلومات موثوقة كافية للإجابة عن سؤالك.\n"
                    f"{CONTACT_TEXT}"
                ),
                "sources": [],
                "answered": False,
            }

        # 4. اختيار النتائج القريبة من أفضل نتيجة
        best_distance = min(item["distance"] for item in results)

        selected = [
            item
            for item in results
            if item["distance"] <= best_distance + SRC_MARGIN
        ]

        # 5. تجهيز السياق
        context_parts = []

        for item in selected:
            metadata = item["metadata"]

            context_parts.append(
                json.dumps(
                    {
                        "service": metadata.get("service", ""),
                        "type": metadata.get("kind", ""),
                        "section": metadata.get("section", ""),
                        "information": item["document"],
                    },
                    ensure_ascii=False,
                )
            )

        context = "\n\n".join(context_parts)

        user_prompt = CONTEXT_TEMPLATE.format(
            context=context,
            question=message,
        )

        # 6. تجهيز سجل المحادثة
        messages = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            }
        ]

        for turn in history[-4:]:
            if turn.get("role") in ("user", "assistant"):
                messages.append(
                    {
                        "role": turn["role"],
                        "content": turn["content"],
                    }
                )

        messages.append(
            {
                "role": "user",
                "content": user_prompt,
            }
        )

        # 7. توليد الإجابة
        answer = await self.ollama.chat(messages)

        if not answer:
            raise RuntimeError("النموذج أعاد إجابة فارغة.")

        # 8. تجهيز المصادر
        sources = []
        seen = set()

        for item in selected:
            metadata = item["metadata"]

            source = {
                "service": metadata.get("service", ""),
                "kind": metadata.get("kind", ""),
                "section": metadata.get("section", ""),
            }

            key = (
                source["service"],
                source["kind"],
            )

            if key not in seen:
                seen.add(key)
                sources.append(source)

        return {
            "answer": answer,
            "sources": sources,
            "answered": True,
        }

    def _log_unanswered(self, message: str):
        try:
            UNANSWERED_LOG.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            with UNANSWERED_LOG.open(
                "a",
                encoding="utf-8",
            ) as file:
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

import difflib
import re
from typing import Any

from app.core.text import normalize_ar
from ingestion.loader import load_services
from ingestion.normalizer import normalize_services


SECTION_LABELS = {
    "description": "الوصف",
    "papers": "الأوراق المطلوبة",
    "fees": "الرسوم",
    "stages": "مراحل التنفيذ",
    "place": "مكان تقديم الخدمة",
    "link": "رابط الخدمة",
}

FIELD_TO_SECTION = {
    "description": "description",
    "papers": "papers",
    "fees": "fees",
    "stages": "stages",
    "requestPlace": "place",
    "electronicDirectorate": "place",
    "physicalPlace": "place",
    "directorate": "place",
    "address": "place",
    "serviceUrl": "link",
}

PLACE_FIELDS = [
    ("requestPlace", "مكان تقديم الطلب"),
    ("electronicDirectorate", "المديرية المختصة"),
    ("directorate", "المديرية"),
    ("physicalPlace", "مكان تقديم الخدمة"),
    ("address", "العنوان"),
]

SIMPLE_FIELDS = {
    "description": "description",
    "papers": "papers",
    "fees": "fees",
    "stages": "stages",
    "link": "serviceUrl",
}


def _stem(token: str) -> str:
    return token[2:] if token.startswith("ال") and len(token) > 4 else token


_LIST_MARK = re.compile(r"^\s*(?:\d+\s*[\.\)\-–:]|[•\-\*·●])\s*")


def format_lines(text: str, numbered: bool) -> str:
    lines = [ln.strip() for ln in text.replace("\r", "").split("\n") if ln.strip()]
    if len(lines) <= 1:
        return lines[0] if lines else ""
    out = []
    for i, line in enumerate(lines, 1):
        line = _LIST_MARK.sub("", line)
        out.append(f"{i}) {line}" if numbered else f"• {line}")
    return "\n".join(out)


class CatalogService:
    """يقرأ ملف الخدمات الأصلي ويعرض أقسامه كما هي (بدون مودل)."""

    def __init__(self):
        self.services: list[dict[str, Any]] = normalize_services(load_services())
        self._names = [normalize_ar(s["name"]) for s in self.services]
        self._name_tokens = [name.split() for name in self._names]
        self._vocab = [
            {
                _stem(t)
                for t in normalize_ar(f"{s['name']} {s.get('description', '')}").split()
                if len(t) >= 3
            }
            for s in self.services
        ]

    def get(self, index: int | None) -> dict[str, Any] | None:
        if index is None or not 0 <= index < len(self.services):
            return None
        return self.services[index]

    def list_services(self) -> list[dict[str, Any]]:
        return [
            {"id": i, "name": s["name"], "kind": s["service_type"]}
            for i, s in enumerate(self.services)
        ]

    def render(self, index: int, key: str) -> str | None:
        service = self.get(index)
        if service is None:
            return None

        if key == "place":
            lines = [
                f"{label}: {str(service.get(field, '')).strip()}"
                for field, label in PLACE_FIELDS
                if str(service.get(field, "")).strip()
            ]
            description = str(service.get("description", "")).strip()
            if lines and "ستتوفر" in description:
                lines.append(f"ملاحظة حول الإتاحة: {description}")
            return "\n".join(lines) or None

        field = SIMPLE_FIELDS.get(key)
        if field is None:
            return None

        text = str(service.get(field, "")).strip()
        if not text:
            return None
        if key in ("papers", "stages"):
            return format_lines(text, numbered=(key == "stages"))
        return text

    def available_sections(self, index: int) -> list[str]:
        return [key for key in SECTION_LABELS if self.render(index, key)]

    def match_name(self, message: str, cutoff: float = 0.85) -> tuple[int | None, float]:
        """
        مطابقة الاسم الرسمي أو عبارة متصلة ومميزة منه.
        لا نقبل عبارة جزئية إذا كانت تشير إلى أكثر من خدمة.
        """
        words = normalize_ar(message).split()
        if not words:
            return None, 0.0

        # المطابقة الحرفية لأطول عبارة من كلمتين أو أكثر داخل اسم الخدمة.
        # هذا ليس قائمة aliases؛ بل التقاط للاسم الذي ذكره المواطن فعلياً.
        exact_matches: list[tuple[int, int]] = []
        max_phrase = min(len(words), max((len(name) for name in self._name_tokens), default=0))
        for phrase_size in range(max_phrase, 1, -1):
            phrases = {
                tuple(words[start:start + phrase_size])
                for start in range(len(words) - phrase_size + 1)
            }
            for index, name_tokens in enumerate(self._name_tokens):
                if any(
                    name_tokens[start:start + phrase_size] == list(phrase)
                    for phrase in phrases
                    for start in range(len(name_tokens) - phrase_size + 1)
                ):
                    exact_matches.append((phrase_size, index))
            if exact_matches:
                longest = max(size for size, _ in exact_matches)
                winners = {index for size, index in exact_matches if size == longest}
                if len(winners) == 1:
                    return winners.pop(), 1.0
                return None, 0.0

        # الإبقاء على fuzzy matching للاسم الكامل والأخطاء الإملائية البسيطة.
        best_index, best_score = None, 0.0
        for i, name in enumerate(self._names):
            count = len(name.split())
            if len(name) < 4 or count > len(words):
                continue
            for start in range(len(words) - count + 1):
                window = " ".join(words[start:start + count])
                score = difflib.SequenceMatcher(None, name, window).ratio()
                if score > best_score:
                    best_index, best_score = i, score

        if best_score >= cutoff:
            return best_index, best_score
        return None, 0.0

    def is_grounded(self, index: int, words: list[str]) -> bool:
        """هل كلمة واحدة على الأقل من السؤال موجودة (أو قريبة) في اسم الخدمة أو وصفها؟"""
        vocab = self._vocab[index]
        for word in words:
            w = _stem(word)
            if w in vocab or difflib.get_close_matches(w, vocab, n=1, cutoff=0.8):
                return True
        return False


import hashlib
import json
import re
from typing import Any


MAX_CHUNK_CHARS = 1200


SECTION_FIELDS = {
    "الوصف": "description",
    "الأوراق المطلوبة": "papers",
    "الرسوم": "fees",
    "مراحل التنفيذ": "stages",
    "مكان تقديم الطلب": "requestPlace",
    "المديرية المختصة": "electronicDirectorate",
    "مكان تقديم الخدمة": "physicalPlace",
    "المديرية": "directorate",
    "العنوان": "address",
    "رابط الخدمة": "serviceUrl",
}


def split_text(
    text: str,
    max_chars: int = MAX_CHUNK_CHARS,
) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()

    if not text:
        return []

    if len(text) <= max_chars:
        return [text]

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + max_chars, len(text))

        if end < len(text):
            boundary = text.rfind(" ", start, end)

            if boundary > start:
                end = boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start = end

    return chunks


def make_record_key(
    service: dict[str, Any],
    index: int,
) -> str:
    """
    إنشاء بصمة مستقرة للسجل.
    نستخدم رقم ترتيبه أيضاً لأن المصدر يحتوي على IDs مكررة.
    """

    fingerprint_data = {
        key: service.get(key, "")
        for key in [
            "name",
            "description",
            "papers",
            "fees",
            "stages",
            "requestPlace",
            "service_type",
            "directorate",
            "address",
        ]
    }

    raw = json.dumps(
        fingerprint_data,
        ensure_ascii=False,
        sort_keys=True,
    )

    digest = hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()[:16]

    return f"record-{index:04d}-{digest}"


def chunk_service(
    service: dict[str, Any],
    index: int,
) -> list[dict[str, Any]]:
    chunks = []

    record_key = make_record_key(service, index)

    service_name = service.get("name", "")
    service_type = service.get("service_type", "")
    original_id = service.get("id", "")

    for section, field in SECTION_FIELDS.items():
        value = service.get(field, "")

        if not isinstance(value, str):
            value = str(value or "")

        parts = split_text(value)

        for part_index, part in enumerate(parts):
            document = (
                f"اسم الخدمة: {service_name}\n"
                f"نوع الخدمة: {service_type}\n"
                f"القسم: {section}\n"
                f"المعلومات: {part}"
            )

            chunk_id = (
                f"{record_key}-"
                f"{field}-"
                f"{part_index:03d}"
            )

            metadata = {
                "service": service_name,
                "kind": service_type,
                "section": section,
                "service_id": str(original_id),
                "record_key": record_key,
                "field": field,
                "chunk_index": part_index,
                "source": "services-list.js",
            }

            chunks.append({
                "id": chunk_id,
                "document": document,
                "metadata": metadata,
            })

    return chunks


def chunk_services(
    services: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    all_chunks = []

    for index, service in enumerate(services):
        all_chunks.extend(
            chunk_service(service, index)
        )

    return all_chunks


from typing import Any


def normalize_service(
    service: dict[str, Any],
) -> dict[str, Any]:
    """
    توحيد بيانات الخدمة دون اختراع أو حذف معلومات.
    """

    normalized = dict(service)

    raw_type = str(
        service.get("requestPlace", "")
    ).strip()

    type_mapping = {
        "إلكتروني": "إلكترونية",
        "إلكترونية": "إلكترونية",
        "مكاني": "ورقية",
        "ورقية": "ورقية",
    }

    if raw_type not in type_mapping:
        raise ValueError(
            f"نوع خدمة غير معروف: {raw_type}"
        )

    normalized["service_type"] = type_mapping[raw_type]

    # توحيد الحقول النصية مع الحفاظ على القيم الفارغة
    text_fields = [
        "name",
        "description",
        "papers",
        "fees",
        "stages",
        "requestPlace",
        "electronicDirectorate",
        "serviceUrl",
        "physicalPlace",
        "directorate",
        "address",
        "image",
        "id",
    ]

    for field in text_fields:
        value = normalized.get(field)

        if value is None:
            normalized[field] = ""
        elif not isinstance(value, str):
            normalized[field] = str(value)

    return normalized


def normalize_services(
    services: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    return [
        normalize_service(service)
        for service in services
    ]

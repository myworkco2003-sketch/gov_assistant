
import json5

from pathlib import Path
from typing import Any

from app.core.config import BASE_DIR


SERVICES_FILE = (
    BASE_DIR
    / "knowledge"
    / "services"
    / "services-list.js"
)


def load_services(
    file_path: Path | None = None,
) -> list[dict[str, Any]]:
    """
    قراءة بيانات الخدمات من ملف JavaScript دون تنفيذ الكود.
    """

    path = file_path or SERVICES_FILE

    if not path.exists():
        raise FileNotFoundError(
            f"ملف الخدمات غير موجود: {path}"
        )

    content = path.read_text(
        encoding="utf-8-sig"
    ).strip()

    if not content:
        raise ValueError(
            f"ملف الخدمات فارغ: {path}"
        )

    # استخراج محتوى المصفوفة من:
    # window.DAMASCUS_SERVICES = [...]
    start = content.find("[")
    end = content.rfind("]")

    if start == -1 or end == -1 or end <= start:
        raise ValueError(
            "لم يتم العثور على مصفوفة الخدمات داخل الملف."
        )

    array_content = content[start:end + 1]

    try:
        services = json5.loads(array_content)
    except Exception as exc:
        raise ValueError(
            f"تعذرت قراءة بيانات الخدمات: {exc}"
        ) from exc

    if not isinstance(services, list):
        raise ValueError(
            "بيانات الخدمات يجب أن تكون مصفوفة."
        )

    if not services:
        raise ValueError(
            "مصفوفة الخدمات لا تحتوي على أي سجل."
        )

    for index, service in enumerate(services):
        if not isinstance(service, dict):
            raise ValueError(
                f"السجل رقم {index + 1} ليس كائناً صالحاً."
            )

        if not str(service.get("name", "")).strip():
            raise ValueError(
                f"اسم الخدمة مفقود في السجل رقم {index + 1}."
            )

        if not str(service.get("requestPlace", "")).strip():
            raise ValueError(
                f"نوع الخدمة مفقود في السجل رقم {index + 1}."
            )

    return services


if __name__ == "__main__":
    records = load_services()

    print("Services file loaded successfully.")
    print(f"Total services: {len(records)}")

    print("\nService types:")

    types = {}

    for service in records:
        kind = str(service.get("requestPlace", "")).strip()
        types[kind] = types.get(kind, 0) + 1

    for kind, count in types.items():
        print(f"- {kind}: {count}")

    print("\nFirst service:")
    print(records[0].get("name"))

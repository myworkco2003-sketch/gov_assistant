"""تقييم المساعد على أسئلة حقيقية، وطباعة النتيجة (ونسبة النجاح).

يحتاج: الخدمة شغّالة + نموذج FastEmbed محمّل + فهرس الإصدار المحدد مبني.

    python -X utf8 -m scripts.eval > eval.txt
    python -X utf8 -m scripts.eval --url http://127.0.0.1:8000 --only complaint

لإظهار المسافات (للمعايرة): شغّل الخدمة مع APP_DEBUG=true و CACHE_TTL_SECONDS=0.
الأسئلة في tests/eval_cases.json، والخروج برمز 1 إذا فشلت أي حالة.
"""

import argparse
import json
import sys
from pathlib import Path

import httpx

CASES_FILE = Path(__file__).resolve().parents[1] / "tests" / "eval_cases.json"


def check(case: dict, data: dict) -> list[str]:
    problems = []

    if data.get("mode") != case["mode"]:
        problems.append(f"الحالة {data.get('mode')} والمتوقع {case['mode']}")

    if "service" in case:
        names = [s["service"] for s in data.get("sources", [])]
        names += [s["label"] for s in data.get("suggestions", [])]
        if not any(case["service"] in name for name in names):
            problems.append(f"الخدمة المتوقعة غير ظاهرة: {case['service']}")

    if "section" in case:
        sections = [s["section"] for s in data.get("sources", [])]
        if not any(case["section"] in section for section in sections):
            problems.append(f"القسم المتوقع غير ظاهر: {case['section']}")

    answer = data.get("answer", "")
    for text in case.get("contains", []):
        if text not in answer:
            problems.append(f"ناقص بالجواب: {text}")
    for text in case.get("not_contains", []):
        if text in answer:
            problems.append(f"ظهر بالجواب ما لا يجب: {text}")

    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the assistant.")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--cases", default=str(CASES_FILE))
    parser.add_argument("--only", help="تشغيل الحالات التي يحتوي معرّفها هذا النص")
    args = parser.parse_args()

    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    last_service: dict[str, int | None] = {}
    failed = 0
    ran = 0

    with httpx.Client(base_url=args.url, timeout=120) as client:
        for case in cases:
            if args.only and args.only not in case["id"]:
                continue

            payload = {"message": case["q"]}
            if "after" in case:
                payload["service_id"] = last_service.get(case["after"])

            try:
                response = client.post("/api/chat", json=payload)
                data = response.json()
                problems = [] if response.status_code == 200 else [f"HTTP {response.status_code}"]
                if response.status_code == 200:
                    problems = check(case, data)
            except Exception as exc:  # الخدمة غير شغّالة مثلًا
                data, problems = {}, [f"خطأ اتصال: {exc!r}"]

            last_service[case["id"]] = data.get("service_id")
            distance = (data.get("debug") or {}).get("best_distance")
            distance_text = f"{distance:.3f}" if isinstance(distance, (int, float)) else "-"

            ran += 1
            status = "PASS" if not problems else "FAIL"
            failed += bool(problems)
            print(f"[{status}] {case['id']:<28} المسافة {distance_text:<6} {case['q']}")
            for problem in problems:
                print(f"         - {problem}")
            if problems and data.get("answer"):
                print("         الجواب:", data["answer"].replace("\n", " ⏎ ")[:200])

    print(f"\nالنتيجة: {ran - failed}/{ran} نجحت")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
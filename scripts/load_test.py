"""Lightweight async load test for the chat API.

Examples:
    python -m scripts.load_test --concurrency 1 --requests 30 --query-mode rotate
    python -m scripts.load_test --concurrency 10 --requests 200 --query-mode rotate
    python -m scripts.load_test --concurrency 20 --requests 300 --query-mode repeated --warmup 3

For a cache-miss run, start the API with CACHE_TTL_SECONDS=0.
For a throughput run without the per-IP limiter, start the API with
RATE_LIMIT_CHAT_PER_MINUTE=0. Test rate limiting separately with its normal value.
"""

import argparse
import asyncio
import json
import math
import time
from collections import Counter
from pathlib import Path

import httpx


BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CASES = BASE_DIR / "tests" / "eval_cases.json"


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def load_queries(path: Path) -> list[str]:
    cases = json.loads(path.read_text(encoding="utf-8"))
    queries = [
        case["q"]
        for case in cases
        if case.get("mode") == "direct" and "after" not in case
    ]
    if not queries:
        raise ValueError(f"No standalone direct-answer queries found in {path}")
    return queries


async def run_test(args: argparse.Namespace) -> dict:
    queries = load_queries(Path(args.cases))
    if args.query:
        queries = [args.query]

    timeout = httpx.Timeout(args.timeout)
    limits = httpx.Limits(
        max_connections=args.concurrency,
        max_keepalive_connections=args.concurrency,
    )

    results: list[dict] = []
    next_request = 0

    async with httpx.AsyncClient(
        base_url=args.url.rstrip("/"),
        timeout=timeout,
        limits=limits,
    ) as client:
        warmup_query = queries[0]
        for _ in range(args.warmup):
            response = await client.post("/api/chat", json={"message": warmup_query})
            response.raise_for_status()

        async def worker() -> None:
            nonlocal next_request
            while next_request < args.requests:
                request_index = next_request
                next_request += 1

                if args.query_mode == "repeated":
                    query = queries[0]
                else:
                    query = queries[request_index % len(queries)]

                started = time.perf_counter()
                try:
                    response = await client.post(
                        "/api/chat",
                        json={"message": query},
                    )
                    elapsed = (time.perf_counter() - started) * 1000
                    try:
                        body = response.json()
                    except ValueError:
                        body = {}

                    results.append({
                        "index": request_index,
                        "status": response.status_code,
                        "latency_ms": elapsed,
                        "mode": body.get("mode"),
                        "error": None,
                    })
                except (httpx.HTTPError, asyncio.TimeoutError) as exc:
                    elapsed = (time.perf_counter() - started) * 1000
                    results.append({
                        "index": request_index,
                        "status": "ERROR",
                        "latency_ms": elapsed,
                        "mode": None,
                        "error": str(exc),
                    })

        started_all = time.perf_counter()
        await asyncio.gather(*(worker() for _ in range(args.concurrency)))
        total_seconds = time.perf_counter() - started_all

    latencies = [item["latency_ms"] for item in results]
    statuses = Counter(str(item["status"]) for item in results)
    modes = Counter(str(item["mode"]) for item in results if item["mode"])
    successful = sum(item["status"] == 200 for item in results)

    report = {
        "url": args.url,
        "requests": len(results),
        "concurrency": args.concurrency,
        "query_mode": args.query_mode,
        "warmup_requests": args.warmup,
        "total_seconds": round(total_seconds, 3),
        "requests_per_second": round(len(results) / total_seconds, 2) if total_seconds else 0,
        "success_rate_percent": round(successful * 100 / len(results), 2) if results else 0,
        "latency_ms": {
            "min": round(min(latencies), 2) if latencies else 0,
            "avg": round(sum(latencies) / len(latencies), 2) if latencies else 0,
            "p50": round(percentile(latencies, 0.50), 2),
            "p95": round(percentile(latencies, 0.95), 2),
            "p99": round(percentile(latencies, 0.99), 2),
            "max": round(max(latencies), 2) if latencies else 0,
        },
        "http_statuses": dict(statuses),
        "response_modes": dict(modes),
        "errors": [
            item for item in results if item["error"]
        ][:10],
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Async load test for Gov Assistant.")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--requests", type=int, default=30)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--warmup", type=int, default=0)
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument(
        "--query-mode",
        choices=("rotate", "repeated"),
        default="rotate",
        help="rotate uses different evaluation questions; repeated uses one question to exercise cache.",
    )
    parser.add_argument("--query", help="Use one custom question instead of the evaluation question bank.")
    parser.add_argument("--output", help="Optional path to save the JSON report.")
    args = parser.parse_args()

    if args.requests <= 0 or args.concurrency <= 0 or args.warmup < 0 or args.timeout <= 0:
        parser.error("requests/concurrency/timeout must be positive and warmup cannot be negative.")

    try:
        report = asyncio.run(run_test(args))
    except (OSError, ValueError, httpx.HTTPError) as exc:
        parser.exit(2, f"Load test could not run: {exc}\n")

    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    print(rendered)

    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
        print(f"Report saved to: {args.output}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Reproducible isolated HTTP load and local Ollama measurements on synthetic input."""

import argparse
import asyncio
import json
import math
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import tempfile
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.consultation import REPLAY
from backend.service import MedLinkService


def percentile(samples, q):
    return round(sorted(samples)[max(0, math.ceil(len(samples) * q) - 1)], 2)


async def load(base, workers, seconds):
    async with httpx.AsyncClient(
        base_url=base, timeout=15, limits=httpx.Limits(max_connections=workers + 2)
    ) as client:
        bundle = (await client.post("/api/workspaces")).raise_for_status().json()
        path = "/api/workspaces/" + bundle["id"]

        def auth(role):
            return {"Authorization": "Bearer " + bundle["roles"][role]}

        version = 1

        async def mutate(role, action, **data):
            nonlocal version
            state = (
                (
                    await client.post(
                        path + "/" + action,
                        headers=auth(role),
                        json=dict(data, version=version),
                    )
                )
                .raise_for_status()
                .json()
            )
            version = state["version"]

        await mutate("clinician", "consultation/start", consent=True)
        await mutate("clinician", "consultation/finalize", mode="replay")
        await mutate(
            "clinician",
            "orders/O-001/approve",
            items=[
                {
                    "product_id": "VAC-FLU-DEMO",
                    "quantity": 2,
                    "explicit_instructions": "Synthetic appointment",
                }
            ],
        )
        await mutate("patient", "location", location="North district")
        latencies, errors = [], []
        start = time.perf_counter()

        async def poll():
            while time.perf_counter() - start < seconds:
                t = time.perf_counter()
                try:
                    (await client.get(path, headers=auth("patient"))).raise_for_status()
                except httpx.HTTPError as exc:
                    errors.append(type(exc).__name__)
                latencies.append((time.perf_counter() - t) * 1000)

        await asyncio.gather(*(poll() for _ in range(workers)))
        elapsed = time.perf_counter() - start

        # Race distinct patient requests for the final two-unit hold.
        async def compete(i):
            response = await client.post(
                path + "/orders/O-001/reserve",
                headers=auth("patient"),
                json={
                    "version": version,
                    "pharmacy": "NORTH",
                    "slot": "S-N-14",
                    "request_key": f"race-{i}",
                    "confirmed": True,
                },
            )
            return response.status_code

        results = await asyncio.gather(*(compete(i) for i in range(workers)))
        state = (
            (await client.get(path, headers=auth("pharmacy"))).raise_for_status().json()
        )
        violations = sum(
            not 0 <= l["reserved"] <= l["on_hand"] for l in state["inventory"]
        )
        violations += sum(not 0 <= s["booked"] <= s["capacity"] for s in state["slots"])
        violations += int(len(state["reservations"]) != 1 or results.count(200) != 1)
        return {
            "clients": workers,
            "duration_s": round(elapsed, 2),
            "reads": len(latencies),
            "reads_per_s": round(len(latencies) / elapsed, 1),
            "p50_ms": percentile(latencies, 0.5),
            "p95_ms": percentile(latencies, 0.95),
            "read_errors": len(errors),
            "booking_ok": results.count(200),
            "expected_stale_conflicts": results.count(409),
            "unexpected_booking_errors": sum(s not in (200, 409) for s in results),
            "invariant_violations": violations,
        }


def http_benchmark(seconds):
    with tempfile.TemporaryDirectory() as temp:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        env = dict(
            os.environ,
            MEDLINK_DB=str(Path(temp) / "load.db"),
            MEDLINK_AI_PROVIDER="fixture",
        )
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.main:app",
                "--port",
                str(port),
                "--no-access-log",
            ],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(100):
                try:
                    if httpx.get(base + "/api/health").is_success:
                        break
                except httpx.HTTPError:
                    time.sleep(0.1)
            return [asyncio.run(load(base, c, seconds)) for c in [1, 10, 50, 100]]
        finally:
            proc.terminate()
            proc.wait(timeout=10)


def models():
    model = os.getenv("MEDLINK_OLLAMA_MODEL", "qwen2.5:3b")
    host = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
    httpx.post(
        host + "/api/generate", json={"model": model, "keep_alive": 0}, timeout=30
    ).raise_for_status()
    transcript = "\n".join(row["speaker"] + ": " + row["text"] for row in REPLAY)
    fixtures = [
        (
            "visit",
            transcript,
            [("VAC-FLU-DEMO", 1, "", ""), ("MED-001", 1, "5 mg", "tablets")],
        ),
        (
            "unknown",
            "Clinician: I order Demo Medication A.",
            [("MED-001", None, "", "")],
        ),
        ("negated", "Clinician: I am not ordering the influenza vaccine.", []),
        ("historical", "Patient: I took Demo Medication A last year.", []),
        ("ambiguous", "Clinician: We could consider the flu vaccine.", []),
        (
            "quantity",
            "Clinician: I prescribe two packages of Demo Medication A, 5 mg tablets.",
            [("MED-001", 2, "5 mg", "tablets")],
        ),
    ]
    service = object.__new__(MedLinkService)
    runs = []
    for label, source, expected in [fixtures[0], *fixtures]:
        service.inference_metrics = {}
        start = time.perf_counter()
        output, provider = service.extract(source)
        elapsed = time.perf_counter() - start
        items = output["items"]
        actual = [
            (i["productId"], i["quantity"], i["strength"], i["form"]) for i in items
        ]
        metrics = service.inference_metrics
        tokens = metrics.get("eval_count")
        duration = metrics.get("eval_duration")
        runs.append(
            {
                "fixture": label,
                "cold": not runs,
                "provider": provider,
                "latency_s": round(elapsed, 3),
                "input_tokens": metrics.get("prompt_eval_count"),
                "output_tokens": tokens,
                "decode_tokens_per_s": round(tokens * 1e9 / duration, 2)
                if tokens and duration
                else None,
                "exact_fields_correct": sorted(actual) == sorted(expected),
                "evidence_grounded": all(i["evidenceQuote"] in source for i in items),
            }
        )
    warm = [r["latency_s"] for r in runs[1:]]
    return {
        "model": model,
        "fixture_scoring": "Exact set of (product, quantity, strength, form) after grounding, including empty sets.",
        "cold_latency_s": runs[0]["latency_s"],
        "warm_p50_s": percentile(warm, 0.5),
        "warm_p95_s": percentile(warm, 0.95),
        "correct_warm_cases": sum(r["exact_fields_correct"] for r in runs[1:]),
        "warm_cases": len(warm),
        "fallbacks": sum(r["provider"] != "ollama" for r in runs),
        "runs": runs,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["http", "model"])
    parser.add_argument("--seconds", type=int, default=10)
    args = parser.parse_args()
    print(
        json.dumps(
            {
                "platform": platform.platform(),
                "python": platform.python_version(),
                "results": http_benchmark(args.seconds)
                if args.mode == "http"
                else models(),
            },
            indent=2,
        )
    )

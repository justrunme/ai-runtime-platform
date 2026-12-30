#!/usr/bin/env python3
"""Kill the primary model under a live gateway and show where each request goes.

Starts two OpenAI-compatible model servers and the real gateway, sends chat requests
through it, kills the primary with SIGKILL and restarts it. Everything printed comes
from the gateway: its response headers and /v1/backends/health. Optionally writes what it prints as an asciicast.

Any server that honours PORT and answers /v1/models and /v1/chat/completions works:

  pip install -e . 'llama-cpp-python[server]'
  python scripts/failover_demo.py \
    --primary  'python -m llama_cpp.server --model qwen2.5-1.5b-instruct-q4_k_m.gguf --port $PORT' \
    --fallback 'python -m llama_cpp.server --model Llama-3.2-1B-Instruct-Q4_K_M.gguf --port $PORT' \
    --cast docs/assets/failover-demo.cast
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
PRIMARY, FALLBACK = "qwen2.5:1.5b", "llama3.2:1b"
GATEWAY_PORT, PRIMARY_PORT, FALLBACK_PORT = 18080, 18081, 18082
GATEWAY = f"http://127.0.0.1:{GATEWAY_PORT}"
# Example prices, so the cost column has something to show. USD per 1M tokens.
PRICE = {PRIMARY: 0.20, FALLBACK: 0.10}
ROUTE = {
    "small-chat": {
        "primary": PRIMARY,
        "fallback": FALLBACK,
        "min_health_score": 50,
        "unhealthy_action": "skip",
    }
}
QUESTIONS = [
    "What does a Kubernetes Service do?",
    "What is a readiness probe?",
    "When should I use a StatefulSet?",
    "What does a PodDisruptionBudget protect?",
    "What is a node taint?",
    "What does KEDA scale on?",
    "What is a sidecar container?",
    "What is GitOps?",
]
COLS, ROWS = 62, 21
BOLD, DIM, RED, GREEN, YELLOW, CYAN = ("1", "2", "31", "32", "33", "36")


class Screen:
    def __init__(self, cast: Path | None) -> None:
        self.cast, self.events, self.started = cast, [], time.monotonic()

    def line(self, text: str = "") -> None:
        print(text, flush=True)
        self.events.append([round(time.monotonic() - self.started, 3), "o", text + "\r\n"])

    def save(self) -> None:
        if self.cast is None:
            return
        header = {"version": 2, "width": COLS, "height": ROWS, "timestamp": int(time.time())}
        hold = [round(time.monotonic() - self.started + 4, 3), "o", ""]  # before a player loops
        rows = [header, *self.events, hold]
        self.cast.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))


def paint(text: str, *codes: str) -> str:
    return f"\x1b[{';'.join(codes)}m{text}\x1b[0m"


def start(command: str, port: int) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        ["bash", "-c", f"exec {command}"],
        env={**os.environ, "PORT": str(port)},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def start_gateway() -> subprocess.Popen[bytes]:
    targets = {
        model: {
            "url": f"http://127.0.0.1:{port}",
            "input_cost_per_million": PRICE[model],
            "output_cost_per_million": PRICE[model],
            "health_path": "/v1/models",
        }
        for model, port in ((PRIMARY, PRIMARY_PORT), (FALLBACK, FALLBACK_PORT))
    }
    env = {
        **os.environ,
        "MODEL_TARGETS": json.dumps(targets),
        "MODEL_ROUTES": json.dumps(ROUTE),
        "GOVERNANCE_MODE": "disabled",
        "BACKEND_HEALTH_INTERVAL_SECONDS": "3",
        "OTEL_SDK_DISABLED": "true",
    }
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.gateway.main:app", "--port", str(GATEWAY_PORT)],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def kill(process: subprocess.Popen[bytes]) -> None:
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def wait_for(url: str, timeout: float = 120) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with contextlib.suppress(httpx.HTTPError):
            if httpx.get(url, timeout=2).is_success:
                return
        time.sleep(0.1)
    raise SystemExit(f"not ready after {timeout:.0f}s: {url}")


def health(client: httpx.Client) -> dict[str, dict]:
    rows = client.get("/v1/backends/health").raise_for_status().json()["backends"]
    return {row["model"]: row for row in rows}


def wait_for_health(client: httpx.Client, model: str, status: str) -> None:
    deadline = time.monotonic() + 60
    while health(client)[model]["status"] != status:
        if time.monotonic() > deadline:
            raise SystemExit(f"{model} never became {status}")
        time.sleep(0.1)


def show_health(screen: Screen, client: httpx.Client) -> None:
    parts = []
    for model, row in health(client).items():
        colour = GREEN if row["score"] >= 50 else RED
        parts.append(f"{model} {paint(f'{row["score"]:<3}', colour, BOLD)}")
    screen.line(f"  {paint('health score', DIM)}   {'   '.join(parts)}")


def ask(screen: Screen, client: httpx.Client, number: int, expected: tuple[str, str]) -> None:
    payload = {
        "model": "small-chat",
        "messages": [{"role": "user", "content": f"{QUESTIONS[number - 1]} One sentence."}],
        "max_tokens": 48,
        "temperature": 0,
    }
    started = time.monotonic()
    response = client.post("/v1/chat/completions", json=payload)
    took = time.monotonic() - started
    response.raise_for_status()
    if not response.json()["choices"][0]["message"]["content"].strip():
        raise SystemExit("the model returned an empty answer")
    model, reason = response.headers["x-selected-backend"], response.headers["x-routing-reason"]
    if (model, reason) != expected:
        raise SystemExit(f"expected {expected}, got {(model, reason)}")
    cost = float(response.headers["x-ai-estimated-cost-usd"])
    colour = {"primary": GREEN, "fallback": YELLOW, "health_score": CYAN}[reason]
    screen.line(
        f"  {number}  {paint(str(response.status_code), GREEN)}  {model:<14}"
        f"{paint(f'{reason:<14}', colour, BOLD)}${cost:.7f}   {took:5.2f} s"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--primary", required=True, help="command that serves the primary on $PORT")
    parser.add_argument("--fallback", required=True, help="command that serves the fallback")
    parser.add_argument("--cast", type=Path, help="write an asciicast here")
    args = parser.parse_args()

    running = {
        PRIMARY: start(args.primary, PRIMARY_PORT),
        FALLBACK: start(args.fallback, FALLBACK_PORT),
    }
    try:
        wait_for(f"http://127.0.0.1:{PRIMARY_PORT}/v1/models")
        wait_for(f"http://127.0.0.1:{FALLBACK_PORT}/v1/models")
        running["gateway"] = start_gateway()
        wait_for(f"{GATEWAY}/healthz")
        with httpx.Client(base_url=GATEWAY, timeout=120) as client:
            for model in (PRIMARY, FALLBACK):
                wait_for_health(client, model, "healthy")
            screen = Screen(args.cast)
            screen.line(paint("AI Runtime Platform: kill the primary model", BOLD))
            screen.line()
            show_health(screen, client)
            screen.line()
            screen.line(paint("  #  code served by     reason        est. cost      time", DIM))
            for number in (1, 2):
                ask(screen, client, number, (PRIMARY, "primary"))
                time.sleep(0.5)
            # The next request normally beats the next health probe, so it needs a retry.
            kill(running[PRIMARY])
            screen.line()
            screen.line(f"  {paint(f'kill -9 {PRIMARY}', RED, BOLD)}")
            ask(screen, client, 3, (FALLBACK, "fallback"))
            wait_for_health(client, PRIMARY, "unhealthy")
            show_health(screen, client)
            for number in (4, 5):
                time.sleep(0.5)
                ask(screen, client, number, (FALLBACK, "health_score"))
            running[PRIMARY] = start(args.primary, PRIMARY_PORT)
            screen.line()
            screen.line(f"  {paint(f'restart {PRIMARY}', GREEN, BOLD)}")
            wait_for_health(client, PRIMARY, "healthy")
            show_health(screen, client)
            for number in (6, 7):
                ask(screen, client, number, (PRIMARY, "primary"))
                time.sleep(0.5)
            screen.line()
            screen.line(paint("  7 of 7 requests answered, one model killed and restarted", BOLD))
            screen.save()
    finally:
        for process in running.values():
            kill(process)


if __name__ == "__main__":
    main()

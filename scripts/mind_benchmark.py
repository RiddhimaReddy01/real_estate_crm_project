#!/usr/bin/env python3
"""Benchmark MIND memory vs no-MIND for the multi-agent loan origination app.

Runs 6 prompts across 3 agents (loan_officer, underwriter, ceo) twice:
  - Round 1: MIND active   (MIND_API_KEY set in .env)
  - Round 2: MIND disabled (MIND_API_KEY cleared via ?disable_mind=1 or env override)

Measures per-prompt:
  - Latency (seconds to done)
  - Response length (characters)
  - Whether the response mentions specific borrower names / numbers

Usage (from project root):
    python scripts/mind_benchmark.py

Requires:
  - Docker stack running on localhost:8000
  - packages/api virtualenv (for websockets)
  - Adjust LOAN_OFFICER_ID below if needed
"""

import asyncio
import json
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

try:
    import websockets
except ImportError:
    print("ERROR: websockets not installed. Run: uv run pip install websockets")
    sys.exit(1)

# A real loan officer UUID from the seeded DB
LOAN_OFFICER_ID = "d1a2b3c4-e5f6-7890-abcd-ef1234567802"
BASE_URL = "ws://localhost:8000/api"

PROMPTS = [
    # (agent_path, query_param, label, message)
    (
        "loan-officer",
        f"dev_user_id={LOAN_OFFICER_ID}",
        "LO: pipeline summary",
        "Give me a full pipeline summary — counts by stage, any urgent items or rate-lock deadlines.",
    ),
    (
        "loan-officer",
        f"dev_user_id={LOAN_OFFICER_ID}",
        "LO: application detail",
        "Show me the details for the most recent application in the underwriting stage.",
    ),
    (
        "loan-officer",
        f"dev_user_id={LOAN_OFFICER_ID}",
        "LO: compliance question",
        "What is the maximum DTI ratio allowed for a conventional loan under our compliance rules?",
    ),
    (
        "underwriter",
        "",
        "UW: risk assessment",
        "What are the key risk factors I should evaluate for a borrower with a 680 credit score, 42% DTI, and 10% down payment on a conventional loan?",
    ),
    (
        "underwriter",
        "",
        "UW: decision criteria",
        "Walk me through the conditions I should issue for a loan with insufficient reserves and a high DTI.",
    ),
    (
        "ceo",
        "",
        "CEO: denial trends",
        "Summarize the denial trends in our pipeline and any patterns in rejection reasons across loan officers.",
    ),
]


@dataclass
class Result:
    label: str
    agent: str
    with_mind: bool
    latency: float
    response_len: int
    response_preview: str
    error: str = ""
    specific_data: bool = field(default=False)  # mentions names/numbers from DB


async def ws_query(agent_path: str, query_params: str, message: str, timeout: int = 45) -> tuple[float, str, str]:
    """Connect to WebSocket, send message, collect done/error response."""
    qs = f"?{query_params}" if query_params else ""
    uri = f"{BASE_URL}/{agent_path}/chat{qs}"
    t0 = time.time()
    try:
        async with websockets.connect(uri, open_timeout=10) as ws:
            await ws.send(json.dumps({"type": "message", "content": message}))
            for _ in range(200):
                try:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=timeout))
                    if msg.get("type") == "done":
                        return time.time() - t0, msg.get("content", ""), ""
                    elif msg.get("type") == "error":
                        return time.time() - t0, "", msg.get("content", "error")
                except TimeoutError:
                    return time.time() - t0, "", f"timeout after {timeout}s"
    except Exception as exc:
        return time.time() - t0, "", str(exc)
    return time.time() - t0, "", "no done received"


SPECIFIC_INDICATORS = [
    # borrower names from seeded data
    "Patricia", "Thomas", "Emily", "Daniel", "Lisa", "Michael",
    "Johnson", "Rodriguez", "Nguyen", "Chang", "Ramirez", "Washington",
    # pipeline metrics
    "13 application", "13 app", "10 application", "10 app",
    # specific numbers
    "678", "682", "710", "720", "740", "680",
]


def has_specific_data(text: str) -> bool:
    low = text.lower()
    return any(ind.lower() in low for ind in SPECIFIC_INDICATORS)


async def run_round(with_mind: bool) -> list[Result]:
    label_prefix = "MIND ON " if with_mind else "MIND OFF"
    results = []
    for agent_path, query_params, label, message in PROMPTS:
        print(f"  [{label_prefix}] {label} ...", end=" ", flush=True)
        latency, response, error = await ws_query(agent_path, query_params, message)
        specific = has_specific_data(response) if response else False
        r = Result(
            label=label,
            agent=agent_path,
            with_mind=with_mind,
            latency=round(latency, 1),
            response_len=len(response),
            response_preview=response[:120].replace("\n", " "),
            error=error,
            specific_data=specific,
        )
        results.append(r)
        status = f"{latency:.1f}s, {len(response)}ch" + (" [specific✓]" if specific else "") + (f" ERROR: {error}" if error else "")
        print(status)
        await asyncio.sleep(0.5)  # small pause between prompts
    return results


def print_table(mind_results: list[Result], nomind_results: list[Result]) -> None:
    print("\n" + "=" * 90)
    print("BENCHMARK RESULTS: MIND ON vs MIND OFF")
    print("=" * 90)
    print(f"{'':35} {'MIND ON':>6} {'OFF':>6} {'ON':>5} {'OFF':>5} {'ON':>4} {'OFF':>4}")
    print("-" * 90)

    for m, n in zip(mind_results, nomind_results):
        lat_diff = m.latency - n.latency
        m.response_len - n.response_len
        spec = ("Y" if m.specific_data else "N") + "/" + ("Y" if n.specific_data else "N")
        print(
            f"{m.label:<35} "
            f"{m.latency:>6.1f} {n.latency:>6.1f} "
            f"{m.response_len:>5} {n.response_len:>5} "
            f"{spec:>9}"
            f"  {'▲' if lat_diff > 1 else '▼' if lat_diff < -1 else '~'}{abs(lat_diff):.1f}s"
        )

    print("-" * 90)
    avg_mind = sum(r.latency for r in mind_results) / len(mind_results)
    avg_no = sum(r.latency for r in nomind_results) / len(nomind_results)
    avg_len_mind = sum(r.response_len for r in mind_results) / len(mind_results)
    avg_len_no = sum(r.response_len for r in nomind_results) / len(nomind_results)
    spec_mind = sum(1 for r in mind_results if r.specific_data)
    spec_no = sum(1 for r in nomind_results if r.specific_data)

    print(f"{'AVERAGES':<35} {avg_mind:>6.1f} {avg_no:>6.1f} {avg_len_mind:>5.0f} {avg_len_no:>5.0f} {spec_mind}/{len(mind_results)}/{spec_no}/{len(nomind_results)}")
    print("=" * 90)
    print("\nSummary:")
    print(f"  Latency  : MIND {'slower' if avg_mind > avg_no else 'faster'} by {abs(avg_mind - avg_no):.1f}s avg ({avg_mind:.1f}s vs {avg_no:.1f}s)")
    print(f"  Richness : MIND responses {'longer' if avg_len_mind > avg_len_no else 'shorter'} by {abs(avg_len_mind - avg_len_no):.0f} chars avg")
    print(f"  Specificity: MIND {spec_mind}/{len(mind_results)} vs no-MIND {spec_no}/{len(nomind_results)} prompts with specific DB data")


async def check_features() -> bool:
    """Verify the API is up and check MIND status."""
    import urllib.request
    try:
        resp = json.load(urllib.request.urlopen("http://localhost:8000/api/features", timeout=5))
        mind_on = resp.get("mind", False)
        print(f"API features: {resp}")
        return mind_on
    except Exception as exc:
        print(f"ERROR: API not reachable: {exc}")
        return False


async def main() -> None:
    print("MIND Benchmark — multi-agent loan origination")
    print("=" * 60)

    mind_active = await check_features()
    if not mind_active:
        print("WARNING: MIND is NOT active. Run with MIND_API_KEY set for the MIND-ON round.")

    print("\nRound 1: MIND ON (current config)")
    mind_results = await run_round(with_mind=True)

    print("\n--- To run MIND OFF round, restart API with MIND_API_KEY='' ---")
    answer = input("\nHave you restarted the API without MIND? (y/n): ").strip().lower()

    if answer == "y":
        # Confirm MIND is off
        mind_now = await check_features()
        if mind_now:
            print("WARNING: MIND still appears active. Proceeding anyway.")
        print("\nRound 2: MIND OFF")
        nomind_results = await run_round(with_mind=False)
        print_table(mind_results, nomind_results)
    else:
        print("\nOnly Round 1 completed. Rerun after disabling MIND for comparison.")
        print("\nRound 1 results:")
        for r in mind_results:
            print(f"  {r.label:<35} {r.latency:>6.1f}s  {r.response_len:>5}ch  {'specific✓' if r.specific_data else ''}")
            if r.error:
                print(f"    ERROR: {r.error}")

    # Save results
    output = Path(__file__).parent / "benchmark_results.json"
    data = {
        "mind_on": [vars(r) for r in mind_results],
        "mind_off": [vars(r) for r in nomind_results] if answer == "y" else [],
    }
    output.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"\nResults saved to {output}")


if __name__ == "__main__":
    asyncio.run(main())

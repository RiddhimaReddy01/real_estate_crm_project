#!/usr/bin/env python3
# This project was developed with assistance from AI tools.
"""Part 1 of 2: Create MIND folder hierarchy for the loan origination project.

Creates a 7-folder tree in MIND and saves the resulting IDs to
scripts/mind_folder_ids.json so Part 2 can reference them when seeding data.

Run from the packages/api directory (where the venv lives):
    uv run python ../../scripts/mind_seed_folders.py

Optional flags:
    --dry-run      Print what would be created without calling MIND
    --debug        Print raw tool schemas and responses
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = ROOT / "scripts" / "mind_folder_ids.json"


# ---------------------------------------------------------------------------
# .env loader (no extra deps)
# ---------------------------------------------------------------------------

def _load_env() -> dict[str, str]:
    env_file = ROOT / ".env"
    if not env_file.exists():
        raise FileNotFoundError(f".env not found at {env_file}")
    env: dict[str, str] = {}
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        env[key.strip()] = val.strip().strip('"').strip("'")
    return env


# ---------------------------------------------------------------------------
# Folder definitions
# ---------------------------------------------------------------------------

FOLDER_DEFS = [
    {
        "key": "root",
        "name": "Loan Origination",
        "parent_key": None,
        "routing_hint": (
            "Top-level folder for all multi-agent loan origination project data. "
            "Contains borrower profiles, application summaries, underwriting decisions, "
            "loan officer pipeline notes, compliance precedents, and CEO analyses."
        ),
    },
    {
        "key": "borrower_profiles",
        "name": "Borrower Profiles",
        "parent_key": "root",
        "routing_hint": (
            "CRM contacts and profiles for mortgage loan applicants. "
            "Store borrower name, email, employer, credit score, income, assets, "
            "and relationship history here. Use when agents recall borrower context."
        ),
    },
    {
        "key": "application_summaries",
        "name": "Application Summaries",
        "parent_key": "root",
        "routing_hint": (
            "Structured summaries of active and historical loan applications. "
            "Includes loan amount, property address, pipeline stage, DTI ratio, "
            "credit score, assigned loan officer, and document status. "
            "Use when agents need application context across sessions."
        ),
    },
    {
        "key": "underwriting_decisions",
        "name": "Underwriting Decisions",
        "parent_key": "root",
        "routing_hint": (
            "Underwriter decisions and rationale for loan approvals, denials, "
            "and conditional approvals. Includes conditions issued, risk factors, "
            "decision reasoning, and comparable precedent cases. "
            "Use when agents recall past underwriting outcomes."
        ),
    },
    {
        "key": "lo_pipeline_notes",
        "name": "LO Pipeline Notes",
        "parent_key": "root",
        "routing_hint": (
            "Loan officer pipeline snapshots, workload summaries, and performance notes. "
            "Covers active application counts by stage, pull-through rates, turn times, "
            "and document quality observations per loan officer. "
            "Use when agents recall LO-specific context."
        ),
    },
    {
        "key": "compliance_precedents",
        "name": "Compliance Precedents",
        "parent_key": "root",
        "routing_hint": (
            "Regulatory guidance, compliance rules, and mortgage origination precedents. "
            "Covers DTI limits, disclosure requirements, fair lending rules, "
            "FHA/VA/USDA eligibility criteria, and product-specific requirements. "
            "Use when agents answer compliance or regulatory questions."
        ),
    },
    {
        "key": "ceo_analyses",
        "name": "CEO Analyses",
        "parent_key": "root",
        "routing_hint": (
            "Executive-level pipeline analyses, denial trend reports, LO performance "
            "summaries, and strategic business observations. "
            "Use when the CEO agent recalls prior analyses or cross-session context."
        ),
    },
]


# ---------------------------------------------------------------------------
# Tool response parser
# ---------------------------------------------------------------------------

def _parse_response(raw) -> dict:
    """Normalize MCP tool response to a plain dict."""
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"raw": raw}
    if isinstance(raw, list) and raw:
        item = raw[0]
        # dict-based content item (langchain-mcp-adapters >= 0.1)
        if isinstance(item, dict):
            text = item.get("text") or str(item)
        else:
            text = getattr(item, "text", None) or str(item)
        try:
            return json.loads(text)
        except (json.JSONDecodeError, TypeError):
            return {"raw": text}
    if isinstance(raw, dict):
        return raw
    return {"raw": str(raw)}


def _extract_id(data: dict) -> str | None:
    """Try common ID field names from MIND API responses."""
    for path in [
        ["folder", "id"],
        ["id"],
        ["folder_id"],
        ["data", "id"],
        ["result", "id"],
    ]:
        node = data
        for key in path:
            if isinstance(node, dict):
                node = node.get(key)
            else:
                node = None
                break
        if node and isinstance(node, str):
            return node
    return None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def run(dry_run: bool = False, debug: bool = False) -> None:
    env = _load_env()
    api_key = env.get("MIND_API_KEY", "")
    mcp_url = env.get("MIND_MCP_URL", "https://m-i-n-d.ai/mcp")

    if not api_key or not api_key.startswith("mind_"):
        print("ERROR: MIND_API_KEY missing or invalid in .env")
        sys.exit(1)

    print(f"MIND MCP URL : {mcp_url}")
    print(f"API key      : {api_key[:12]}...{api_key[-6:]}")
    print(f"Output file  : {OUTPUT_PATH}")
    print()

    if dry_run:
        print("[DRY RUN] Folders that would be created:")
        for fd in FOLDER_DEFS:
            parent = f" (child of {fd['parent_key']})" if fd["parent_key"] else " (root)"
            print(f"  {fd['name']}{parent}")
        return

    from langchain_mcp_adapters.client import MultiServerMCPClient

    client = MultiServerMCPClient(
        {
            "mind": {
                "transport": "streamable_http",
                "url": mcp_url,
                "headers": {"Authorization": f"Bearer {api_key}"},
            }
        }
    )

    folder_ids: dict[str, str] = {}

    tools = await client.get_tools()
    print(f"Connected: {len(tools)} tools available")

    folder_tool = next((t for t in tools if t.name == "mind_folders"), None)
    if folder_tool is None:
        print("ERROR: mind_folders tool not found in MIND MCP server")
        print("Available tools:", sorted(t.name for t in tools))
        sys.exit(1)

    if debug:
        schema = getattr(folder_tool, "args_schema", None)
        if schema:
            schema_dict = schema if isinstance(schema, dict) else getattr(schema, "schema", lambda: schema)()
            print(f"\n[DEBUG] mind_folders schema:\n{json.dumps(schema_dict, indent=2, default=str)}\n")

    print(f"\nCreating {len(FOLDER_DEFS)} folders...\n")

    for fd in FOLDER_DEFS:
        args: dict = {
            "action": "create",
            "name": fd["name"],
            "routing_hint": fd["routing_hint"],
        }
        parent_key = fd["parent_key"]
        if parent_key and parent_key in folder_ids:
            args["parent_id"] = folder_ids[parent_key]

        indent = "  " if parent_key else ""
        print(f"{indent}Creating: {fd['name']} ...", end=" ", flush=True)

        try:
            raw = await folder_tool.ainvoke(args)
            if debug:
                print(f"\n  [DEBUG] raw response: {str(raw)[:300]}")
            data = _parse_response(raw)
            folder_id = _extract_id(data)
            if folder_id:
                folder_ids[fd["key"]] = folder_id
                print(f"OK  (id={folder_id})")
            else:
                print("WARNING -- no ID found in response")
                if debug:
                    print(f"  full response: {data}")
                folder_ids[fd["key"]] = "unknown"
        except Exception as exc:
            print(f"ERROR: {exc}")
            folder_ids[fd["key"]] = "error"

    print("\nResults:")
    for key, fid in folder_ids.items():
        print(f"  {key:<25} {fid}")

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(folder_ids, f, indent=2)
    print(f"\nSaved to {OUTPUT_PATH}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Print plan without calling MIND")
    parser.add_argument("--debug", action="store_true", help="Print raw schemas and responses")
    args = parser.parse_args()
    asyncio.run(run(dry_run=args.dry_run, debug=args.debug))


if __name__ == "__main__":
    main()

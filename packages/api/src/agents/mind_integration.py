# This project was developed with assistance from AI tools.
"""MIND MCP client -- persistent memory and knowledge graph recall for agents.

MIND (m-i-n-d.ai) gives agents access to a living knowledge graph that
survives across sessions.  Three tools handle most use cases:

  mind_context  -- load standing context at session start
  mind_query    -- retrieve evidence with hybrid (semantic + graph) recall
  mind_remember -- save decisions, outcomes, and facts for future sessions

Configure by setting MIND_API_KEY (prefix ``mind_``) and optionally
MIND_MCP_URL.  When MIND_API_KEY is unset the module is a no-op and agents
fall back to native tools only.
"""

import asyncio
import json
import logging
from uuid import UUID

from db import Application, AuditEvent
from db.enums import UserRole
from langchain_mcp_adapters.client import MultiServerMCPClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..schemas.auth import UserContext
from ..services.scope import apply_data_scope

logger = logging.getLogger(__name__)

_client: MultiServerMCPClient | None = None
_tools: list = []
_connected: bool = False


async def init_mind_client(url: str, api_key: str) -> None:
    """Connect to the MIND remote MCP server and cache the tool list."""
    global _client, _tools, _connected

    _client = MultiServerMCPClient(
        {
            "mind": {
                "transport": "streamable_http",
                "url": url,
                "headers": {"Authorization": f"Bearer {api_key}"},
            }
        }
    )
    try:
        logger.info("Connecting to MIND MCP at %s", url)
        _tools = await _client.get_tools()
        _connected = True
        logger.info("MIND MCP initialized: %d tools loaded", len(_tools))
    except Exception as exc:
        logger.warning(
            "MIND MCP at %s unreachable, continuing without MIND tools: %s",
            url,
            exc,
        )
        _client = None
        _tools = []
        _connected = False


async def shutdown_mind_client() -> None:
    """Release MIND client references on shutdown."""
    global _client, _tools, _connected
    _client = None
    _tools = []
    _connected = False
    logger.info("MIND MCP client shut down")


def get_mind_tools() -> list:
    """Return cached MIND tools as LangChain StructuredTool instances."""
    return list(_tools)


def is_mind_available() -> bool:
    """Return True if MIND connected successfully at startup."""
    return _connected


def _get_tool(name: str):
    """Return a loaded MIND tool by name, or None if MIND unavailable."""
    return next((t for t in _tools if t.name == name), None)


async def remember(content: str, tags: list[str] | None = None) -> None:
    """Save a fact or decision to MIND. No-op when MIND is not configured."""
    tool = _get_tool("mind_remember")
    if tool is None:
        return
    try:
        payload: dict = {"content": content}
        if tags:
            payload["tags"] = tags
        await tool.ainvoke(payload)
    except Exception as exc:
        logger.debug("mind_remember failed (non-fatal): %s", exc)


def _borrower_handoff_content(application_id: int, reference: str) -> str:
    return (
        f"Application #{application_id} workflow milestone: borrower submission. "
        f"Memory receipt: {reference}."
    )


async def remember_borrower_handoff(application_id: int, reference: str) -> None:
    """Store a receipt for a committed handoff with no borrower financial or identity fields."""
    tool = _get_tool("mind_remember")
    if tool is None:
        return
    try:
        await asyncio.wait_for(
            tool.ainvoke(
                {
                    "action": "create",
                    "title": f"CRM borrower handoff {reference}",
                    "content": _borrower_handoff_content(application_id, reference),
                }
            ),
            timeout=5,
        )
    except Exception:
        logger.debug("Mind borrower handoff write failed for application %s", application_id)


def _mind_result_payload(result: object) -> dict:
    if isinstance(result, list) and result and isinstance(result[0], dict):
        result = result[0].get("text")
    if isinstance(result, str):
        result = json.loads(result)
    return result if isinstance(result, dict) else {}


async def recall_borrower_handoff(
    session: AsyncSession,
    user: UserContext,
    application_id: int,
) -> str | None:
    """Return a fixed historical fact once both the local audit and Mind confirm it."""
    tool = _get_tool("mind_remember")
    if (
        tool is None
        or user.role != UserRole.BORROWER
        or not user.data_scope.own_data_only
        or user.data_scope.user_id != user.user_id
    ):
        return None

    reference_column = AuditEvent.event_data["mind_reference"].as_string()
    stmt = (
        select(AuditEvent.event_data)
        .select_from(AuditEvent)
        .join(Application, Application.id == AuditEvent.application_id)
        .where(
            AuditEvent.application_id == application_id,
            AuditEvent.event_type == "application_handoff",
            AuditEvent.user_id == user.user_id,
            AuditEvent.event_data["action"].as_string() == "borrower_submission",
            reference_column.is_not(None),
        )
        .order_by(AuditEvent.id.desc())
        .limit(1)
    )
    event_data = await session.scalar(apply_data_scope(stmt, user.data_scope, user))
    reference = event_data.get("mind_reference") if isinstance(event_data, dict) else None
    if not isinstance(reference, str):
        return None
    try:
        if str(UUID(reference)) != reference:
            return None
    except ValueError:
        return None

    try:
        search_result = await asyncio.wait_for(
            tool.ainvoke({"action": "search", "query": reference, "limit": 3}),
            timeout=3,
        )
        # Mind search returns metadata with empty content. Read the exact title's
        # full entry and require its canonical content before presenting recall.
        expected_title = f"CRM borrower handoff {reference}"
        entry_id = next(
            (
                record["entry_id"]
                for record in _mind_result_payload(search_result).get("entries", [])
                if isinstance(record, dict)
                and record.get("title") == expected_title
                and isinstance(record.get("entry_id"), str)
            ),
            None,
        )
        if entry_id is None:
            return None
        full_result = await asyncio.wait_for(
            tool.ainvoke({"action": "get", "item_id": entry_id}),
            timeout=3,
        )
        entry = _mind_result_payload(full_result)
        if (
            entry.get("entry_id") == entry_id
            and entry.get("title") == expected_title
            and entry.get("content") == _borrower_handoff_content(application_id, reference)
        ):
            officer_name = event_data.get("to_name")
            recipient = (
                officer_name
                if isinstance(officer_name, str) and officer_name.strip()
                else "a loan officer"
            )
            return f"Mind recalled that application #{application_id} was originally submitted to {recipient} for review."
    except Exception:
        logger.debug("Mind borrower handoff lookup failed for application %s", application_id)
    return None


async def create_task(task_id: str, payload: dict) -> None:
    """Write a pending task to MIND (best-effort, for cross-process visibility)."""
    tool = _get_tool("mind_tasks")
    if tool is None:
        return
    try:
        await tool.ainvoke(
            {
                "action": "create",
                "title": f"proposal_{task_id[:8]}",
                "description": json.dumps({**payload, "proposal_id": task_id}),
                "status": "open",
            }
        )
    except Exception as exc:
        logger.debug("mind_tasks create failed (non-fatal): %s", exc)

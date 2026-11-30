"""Verify borrower memory receipts through the scoped Mind integration."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, call

import pytest
from db.enums import UserRole

from src.agents import mind_integration
from src.schemas.auth import DataScope, UserContext

REFERENCE = "1b990949-391a-4c4d-ac9c-4b832cd73c08"
TITLE = f"CRM borrower handoff {REFERENCE}"
ENTRY_ID = "receipt-id"


def _search_response():
    return [
        {
            "type": "text",
            "text": json.dumps(
                {
                    "entries": [
                        {
                            "entry_id": "other-receipt",
                            "title": "Unrelated content",
                            "content": None,
                        },
                        {"entry_id": ENTRY_ID, "title": TITLE, "content": None},
                    ],
                    "total": 2,
                }
            ),
        }
    ]


@pytest.fixture
def borrower():
    return UserContext(
        user_id="borrower-1",
        role=UserRole.BORROWER,
        email="borrower@example.test",
        name="Demo Borrower",
        data_scope=DataScope(own_data_only=True, user_id="borrower-1"),
    )


@pytest.fixture
def mind_tool(monkeypatch):
    tool = SimpleNamespace(name="mind_remember", ainvoke=AsyncMock())
    monkeypatch.setattr(mind_integration, "_tools", [tool])
    return tool


@pytest.mark.asyncio
async def test_borrower_handoff_recall_validates_matching_receipt(borrower, mind_tool):
    await mind_integration.remember_borrower_handoff(10, REFERENCE)
    write = mind_tool.ainvoke.call_args.args[0]
    assert write["action"] == "create"
    assert "borrower-1" not in write["content"]
    mind_tool.ainvoke.side_effect = [
        _search_response(),
        [
            {
                "type": "text",
                "text": json.dumps(
                    {
                        "entry_id": ENTRY_ID,
                        "title": TITLE,
                        "content": write["content"],
                    }
                ),
            }
        ],
    ]
    session = SimpleNamespace(
        scalar=AsyncMock(
            return_value={
                "mind_reference": REFERENCE,
                "to_name": "Demo Officer",
            }
        )
    )

    result = await mind_integration.recall_borrower_handoff(session, borrower, 10)

    assert (
        result
        == "Mind recalled that application #10 was originally submitted to Demo Officer for review."
    )
    assert mind_tool.ainvoke.await_args_list[-2:] == [
        call({"action": "search", "query": REFERENCE, "limit": 3}),
        call({"action": "get", "item_id": ENTRY_ID}),
    ]
    statement = session.scalar.call_args.args[0].compile()
    assert "borrowers.keycloak_user_id" in str(statement)
    assert "borrower-1" in statement.params.values()
    assert 10 in statement.params.values()


@pytest.mark.asyncio
async def test_borrower_handoff_without_scoped_audit_never_calls_mind(borrower, mind_tool):
    session = SimpleNamespace(scalar=AsyncMock(return_value=None))

    assert await mind_integration.recall_borrower_handoff(session, borrower, 22) is None
    mind_tool.ainvoke.assert_not_awaited()


@pytest.mark.asyncio
async def test_borrower_handoff_ignores_other_records_and_mind_errors(borrower, mind_tool):
    session = SimpleNamespace(scalar=AsyncMock(return_value={"mind_reference": REFERENCE}))
    mind_tool.ainvoke.side_effect = [
        _search_response(),
        {
            "entry_id": ENTRY_ID,
            "title": TITLE,
            "content": f"Application #99 workflow milestone: borrower submission. Memory receipt: {REFERENCE}.",
        },
    ]

    assert await mind_integration.recall_borrower_handoff(session, borrower, 10) is None
    mind_tool.ainvoke.side_effect = TimeoutError

    assert await mind_integration.recall_borrower_handoff(session, borrower, 10) is None

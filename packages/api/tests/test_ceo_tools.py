# This project was developed with assistance from AI tools.
"""Tests for CEO executive assistant tools (S-5-F13-06, F13-07, F13-08)."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.schemas.analytics import (
    DenialReason,
    DenialTrendPoint,
    DenialTrends,
    LOPerformanceRow,
    LOPerformanceSummary,
    PipelineSummary,
    StageCount,
    StageTurnTime,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_CEO_STATE = {
    "user_id": "ceo-001",
    "user_role": "ceo",
    "user_email": "ceo@example.com",
    "user_name": "CEO User",
}

_NOW = datetime(2026, 2, 15, 12, 0, 0, tzinfo=UTC)


def _mock_session_ctx():
    """Create an async context manager that yields a mock session."""
    mock_session = AsyncMock()
    mock_session.commit = AsyncMock()
    ctx = AsyncMock()
    ctx.__aenter__ = AsyncMock(return_value=mock_session)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return ctx, mock_session


# ---------------------------------------------------------------------------
# ceo_pipeline_summary
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.get_pipeline_summary")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_pipeline_summary_returns_formatted_output(
    mock_audit, mock_get_pipeline, mock_session_cls
):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    mock_get_pipeline.return_value = PipelineSummary(
        total_applications=42,
        active_applications=25,
        by_stage=[
            StageCount(stage="application", count=10),
            StageCount(stage="underwriting", count=15),
            StageCount(stage="closed", count=17),
        ],
        pull_through_rate=40.5,
        avg_days_to_close=28.3,
        turn_times=[
            StageTurnTime(
                from_stage="application", to_stage="underwriting", avg_days=5.2, sample_size=8
            ),
        ],
        time_range_days=90,
        computed_at=_NOW,
    )

    from src.agents.ceo_tools import ceo_pipeline_summary

    result = await ceo_pipeline_summary.ainvoke({"days": 90, "state": _CEO_STATE})

    assert "Pipeline Summary (90-day window)" in result
    assert "Total active applications: 25" in result
    assert "Pull-through rate: 40.5%" in result
    assert "Average days to close: 28.3" in result
    assert "Application -> Underwriting: 5.2 days" in result
    mock_audit.assert_called_once()


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.get_pipeline_summary")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_pipeline_summary_no_turn_times(mock_audit, mock_get_pipeline, mock_session_cls):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    mock_get_pipeline.return_value = PipelineSummary(
        total_applications=5,
        active_applications=5,
        by_stage=[StageCount(stage="application", count=5)],
        pull_through_rate=0.0,
        avg_days_to_close=None,
        turn_times=[],
        time_range_days=30,
        computed_at=_NOW,
    )

    from src.agents.ceo_tools import ceo_pipeline_summary

    result = await ceo_pipeline_summary.ainvoke({"days": 30, "state": _CEO_STATE})

    assert "Pull-through rate: 0.0%" in result
    assert "Turn times" not in result
    assert "Average days to close" not in result


# ---------------------------------------------------------------------------
# ceo_denial_trends
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.get_denial_trends")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_denial_trends_returns_formatted_output(
    mock_audit, mock_get_denial, mock_session_cls
):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    mock_get_denial.return_value = DenialTrends(
        overall_denial_rate=15.0,
        total_decisions=20,
        total_denials=3,
        trend=[
            DenialTrendPoint(period="2026-01", denial_rate=10.0, denial_count=1, total_decided=10),
            DenialTrendPoint(period="2026-02", denial_rate=20.0, denial_count=2, total_decided=10),
        ],
        top_reasons=[DenialReason(reason="High DTI", count=2, percentage=66.7)],
        by_product={"conventional_30": 12.0, "fha": 20.0},
        time_range_days=90,
        computed_at=_NOW,
    )

    from src.agents.ceo_tools import ceo_denial_trends

    result = await ceo_denial_trends.ainvoke({"days": 90, "state": _CEO_STATE})

    assert "Overall denial rate: 15.0%" in result
    assert "High DTI: 2 (66.7%)" in result
    assert "conventional_30: 12.0%" in result


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.get_denial_trends")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_denial_trends_invalid_product(mock_audit, mock_get_denial, mock_session_cls):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    mock_get_denial.side_effect = ValueError("Unknown product 'invalid'")

    from src.agents.ceo_tools import ceo_denial_trends

    result = await ceo_denial_trends.ainvoke({"product": "invalid", "state": _CEO_STATE})

    assert "Unknown product" in result


# ---------------------------------------------------------------------------
# ceo_lo_performance
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.get_lo_performance")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_lo_performance_returns_formatted_output(mock_audit, mock_get_lo, mock_session_cls):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    mock_get_lo.return_value = LOPerformanceSummary(
        loan_officers=[
            LOPerformanceRow(
                lo_id="lo-james",
                lo_name="James Torres",
                active_count=8,
                closed_count=12,
                pull_through_rate=60.0,
                avg_days_to_underwriting=4.5,
                avg_days_conditions_to_cleared=3.2,
                denial_rate=8.3,
            ),
        ],
        time_range_days=90,
        computed_at=_NOW,
    )

    from src.agents.ceo_tools import ceo_lo_performance

    result = await ceo_lo_performance.ainvoke({"days": 90, "state": _CEO_STATE})

    assert "James Torres" in result
    assert "Active pipeline: 8" in result
    assert "Pull-through rate: 60.0%" in result
    assert "Denial rate: 8.3%" in result


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.get_lo_performance")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_lo_performance_no_data(mock_audit, mock_get_lo, mock_session_cls):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    mock_get_lo.return_value = LOPerformanceSummary(
        loan_officers=[],
        time_range_days=90,
        computed_at=_NOW,
    )

    from src.agents.ceo_tools import ceo_lo_performance

    result = await ceo_lo_performance.ainvoke({"days": 90, "state": _CEO_STATE})

    assert "No loan officer data found" in result


# ---------------------------------------------------------------------------
# ceo_application_lookup
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_application_lookup_by_id(mock_audit, mock_session_cls):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    mock_app = MagicMock()
    mock_app.id = 100
    mock_app.stage = MagicMock(value="underwriting")
    mock_app.assigned_to = "lo-james"
    mock_app.loan_type = MagicMock(value="conventional_30")
    mock_app.loan_amount = 350000.0
    mock_app.property_address = "123 Main St"
    mock_app.application_borrowers = []

    mock_result = MagicMock()
    mock_result.scalars.return_value.unique.return_value.all.return_value = [mock_app]
    mock_session.execute = AsyncMock(return_value=mock_result)

    from src.agents.ceo_tools import ceo_application_lookup

    with patch("src.agents.ceo_tools.get_conditions", new_callable=AsyncMock) as conditions:
        conditions.return_value = [
            {"description": "Verify income", "due_date": "2026-02-20", "status": "open"}
        ]
        result = await ceo_application_lookup.ainvoke({"application_id": 100, "state": _CEO_STATE})
    assert "Verify income (open, due 2026-02-20)" in result

    assert "Application #100" in result
    assert "Underwriting" in result
    assert "lo-james" in result


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_application_lookup_not_found(mock_audit, mock_session_cls):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    mock_result = MagicMock()
    mock_result.scalars.return_value.unique.return_value.all.return_value = []
    mock_session.execute = AsyncMock(return_value=mock_result)

    from src.agents.ceo_tools import ceo_application_lookup

    result = await ceo_application_lookup.ainvoke({"borrower_name": "Nobody", "state": _CEO_STATE})

    assert "No applications found" in result
    assert "Try searching by application ID" in result


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_application_lookup_no_params(mock_audit, mock_session_cls):
    from src.agents.ceo_tools import ceo_application_lookup

    result = await ceo_application_lookup.ainvoke({"state": _CEO_STATE})

    assert "Please provide either" in result


# ---------------------------------------------------------------------------
# ceo_audit_trail
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.get_events_by_application")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_audit_trail_returns_events(mock_audit, mock_get_events, mock_session_cls):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    evt = MagicMock()
    evt.timestamp = datetime(2026, 2, 1, 10, 0, 0, tzinfo=UTC)
    evt.event_type = "decision"
    evt.user_id = "lo-james"
    evt.user_role = "underwriter"
    evt.decision_id = 5
    evt.event_data = {"decision_type": "conditional_approval", "sensitive_field": "secret"}
    mock_get_events.return_value = [evt]

    from src.agents.ceo_tools import ceo_audit_trail

    result = await ceo_audit_trail.ainvoke({"application_id": 100, "state": _CEO_STATE})

    assert "Audit trail for application #100" in result
    assert "2026-02-01T10:00:00+00:00" in result
    assert '"decision_type": "conditional_approval"' in result
    assert "lo-james" in result
    assert "underwriter" in result
    assert "sensitive_field" not in result
    assert "/ceo/loans/100" in result


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.get_events_by_application")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_audit_trail_empty(mock_audit, mock_get_events, mock_session_cls):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    mock_get_events.return_value = []

    from src.agents.ceo_tools import ceo_audit_trail

    result = await ceo_audit_trail.ainvoke({"application_id": 999, "state": _CEO_STATE})

    assert "No audit events found" in result


# ---------------------------------------------------------------------------
# ceo_decision_trace
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.get_decision_trace")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_decision_trace_returns_formatted(mock_audit, mock_get_trace, mock_session_cls):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    mock_get_trace.return_value = {
        "decision_id": 5,
        "application_id": 100,
        "decision_type": "approved",
        "decided_by": "uw-001",
        "rationale": "Strong financials",
        "ai_recommendation": "approve",
        "ai_agreement": True,
        "override_rationale": None,
        "events_by_type": {
            "stage_transition": [1, 2],
            "compliance_check": [3],
        },
        "total_events": 3,
    }

    from src.agents.ceo_tools import ceo_decision_trace

    result = await ceo_decision_trace.ainvoke({"decision_id": 5, "state": _CEO_STATE})

    assert "Decision #5 Trace" in result
    assert "Application: #100" in result
    assert "Strong financials" in result
    assert "AI agreement: Yes" in result
    assert "stage_transition: 2 event(s)" in result


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.get_decision_trace")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_decision_trace_not_found(mock_audit, mock_get_trace, mock_session_cls):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    mock_get_trace.return_value = None

    from src.agents.ceo_tools import ceo_decision_trace

    result = await ceo_decision_trace.ainvoke({"decision_id": 999, "state": _CEO_STATE})

    assert "Decision 999 not found" in result


# ---------------------------------------------------------------------------
# ceo_audit_search
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.search_events")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_audit_search_returns_results(mock_audit, mock_search, mock_session_cls):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    evt = MagicMock()
    evt.timestamp = datetime(2026, 2, 10, 8, 0, 0, tzinfo=UTC)
    evt.event_type = "stage_transition"
    evt.application_id = 100
    evt.user_id = "lo-james"
    mock_search.return_value = [evt]

    from src.agents.ceo_tools import ceo_audit_search

    result = await ceo_audit_search.ainvoke(
        {"days": 7, "event_type": "stage_transition", "state": _CEO_STATE}
    )

    assert "Audit search results (1 events)" in result
    assert "stage_transition" in result
    assert "app #100" in result


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.search_events")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_audit_search_no_results(mock_audit, mock_search, mock_session_cls):
    ctx, mock_session = _mock_session_ctx()
    mock_session_cls.return_value = ctx

    mock_search.return_value = []

    from src.agents.ceo_tools import ceo_audit_search

    result = await ceo_audit_search.ainvoke({"days": 1, "state": _CEO_STATE})

    assert "No audit events found" in result


# ---------------------------------------------------------------------------
# Chat endpoint registration
# ---------------------------------------------------------------------------


def test_ceo_chat_router_registered():
    """CEO chat router should have WebSocket and history routes."""
    from src.routes.ceo_chat import router

    paths = [r.path for r in router.routes]
    assert "/ceo/chat" in paths
    assert "/ceo/conversations/history" in paths


def test_ceo_agent_registered():
    """CEO assistant should be in the agent registry."""
    from src.agents.registry import _AGENT_MODULES

    assert "ceo-assistant" in _AGENT_MODULES


def test_ceo_agent_config_exists():
    """YAML config file for ceo-assistant should exist."""
    from src.agents.registry import load_agent_config

    config = load_agent_config("ceo-assistant")
    assert config["agent"]["name"] == "ceo_assistant"
    assert config["agent"]["persona"] == "ceo"


@pytest.mark.asyncio
@patch("src.agents.ceo_tools.SessionLocal")
@patch("src.agents.ceo_tools.list_applications")
@patch("src.agents.ceo_tools.write_audit_event", new_callable=AsyncMock)
async def test_latest_loans_uses_dashboard_query(mock_audit, mock_list, mock_session_cls):
    from types import SimpleNamespace

    from db.enums import ApplicationStage

    from src.agents.ceo_tools import ceo_latest_loans

    ctx, session = _mock_session_ctx()
    mock_session_cls.return_value = ctx
    mock_list.return_value = (
        [SimpleNamespace(id=100, stage=ApplicationStage.UNDERWRITING, created_at=_NOW)],
        3,
    )

    with patch("src.agents.ceo_tools.get_loan_oversight", new_callable=AsyncMock) as oversight:
        oversight.return_value = {
            100: SimpleNamespace(
                open_conditions=2,
                overdue_conditions=1,
                days_in_stage=8,
                last_milestone="stage_transition",
                last_milestone_at=_NOW,
            )
        }
        result = await ceo_latest_loans.ainvoke(
            {
                "order": "created_at",
                "stage": "underwriting",
                "limit": 2,
                "stalled_only": True,
                "overdue_only": True,
                "state": _CEO_STATE,
            }
        )
    assert "Open conditions: 2, overdue: 1" in result

    assert "Newest applications (1 of 3 matching)" in result
    assert "/ceo/loans/100" in result
    args, kwargs = mock_list.await_args
    assert args[0] is session
    assert args[1].user_id == "ceo-001"
    assert kwargs == {
        "limit": 2,
        "filter_stage": ApplicationStage.UNDERWRITING,
        "filter_stalled": True,
        "filter_overdue": True,
        "sort_by": "created_at",
    }
    mock_audit.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("mind_connected", [False, True])
async def test_ceo_graph_keeps_native_tools_and_only_exposes_mind_recall(mind_connected):
    from types import SimpleNamespace

    from src.agents.ceo_assistant import build_graph

    memory = (
        [
            SimpleNamespace(name=name, ainvoke=AsyncMock())
            for name in ("mind_context", "mind_query", "mind_remember")
        ]
        if mind_connected
        else []
    )
    with (
        patch("src.agents.ceo_assistant.get_mind_tools", return_value=memory),
        patch("src.agents.ceo_assistant.build_agent_graph") as compile_graph,
    ):
        build_graph({})

    registered = {tool.name: tool for tool in compile_graph.call_args.args[1]}
    assert {"ceo_latest_loans", "ceo_audit_trail", "ceo_application_lookup"} <= registered.keys()
    assert ("mind_context" in registered) is mind_connected
    assert ("mind_query" in registered) is mind_connected
    assert "mind_remember" not in registered
    if mind_connected:
        await registered["mind_context"].ainvoke({})
        memory[0].ainvoke.assert_awaited_once_with({"action": "load", "sections": ["priorities"]})
        await registered["mind_query"].ainvoke({"query_text": "Prior pipeline analysis"})
        memory[1].ainvoke.assert_awaited_once_with(
            {
                "query": "Prior pipeline analysis",
                "mode": "hybrid",
                "retrieve_only": True,
            }
        )

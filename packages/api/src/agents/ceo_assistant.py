# This project was developed with assistance from AI tools.
"""CEO executive assistant -- LangGraph agent for authenticated CEO users.

Tools: ceo_pipeline_summary, ceo_denial_trends, ceo_lo_performance,
ceo_latest_loans, ceo_application_lookup, ceo_audit_trail, ceo_decision_trace,
ceo_audit_search, ceo_model_latency, ceo_model_token_usage,
ceo_model_errors, ceo_model_routing, product_info.
"""

from typing import Any

from langchain_core.tools import StructuredTool

from .base import build_agent_graph
from .ceo_tools import (
    ceo_application_lookup,
    ceo_audit_search,
    ceo_audit_trail,
    ceo_decision_trace,
    ceo_denial_trends,
    ceo_latest_loans,
    ceo_lo_performance,
    ceo_model_errors,
    ceo_model_latency,
    ceo_model_routing,
    ceo_model_token_usage,
    ceo_pipeline_summary,
)
from .mind_integration import get_mind_tools
from .tools import product_info


def _memory_tools() -> list[StructuredTool]:
    """Expose the read operations of the shared MIND connector."""
    available = {tool.name: tool for tool in get_mind_tools()}
    tools = []
    context = available.get("mind_context")
    query = available.get("mind_query")

    if context is not None:

        async def load_context():
            return await context.ainvoke({"action": "load", "sections": ["priorities"]})

        tools.append(
            StructuredTool.from_function(
                coroutine=load_context,
                name="mind_context",
                description="Recall standing executive priorities from MIND.",
            )
        )

    if query is not None:

        async def recall_prior_analysis(query_text: str):
            return await query.ainvoke(
                {
                    "query": query_text,
                    "mode": "hybrid",
                    "retrieve_only": True,
                }
            )

        tools.append(
            StructuredTool.from_function(
                coroutine=recall_prior_analysis,
                name="mind_query",
                description="Find prior executive analyses and follow-ups in MIND.",
            )
        )
    return tools


def build_graph(config: dict[str, Any], checkpointer=None):
    """Build a routed LangGraph graph for the CEO assistant."""
    native_tools = [
        ceo_pipeline_summary,
        ceo_denial_trends,
        ceo_lo_performance,
        ceo_latest_loans,
        ceo_application_lookup,
        ceo_audit_trail,
        ceo_decision_trace,
        ceo_audit_search,
        ceo_model_latency,
        ceo_model_token_usage,
        ceo_model_errors,
        ceo_model_routing,
        product_info,
    ]
    return build_agent_graph(
        config,
        native_tools + _memory_tools(),
        checkpointer=checkpointer,
    )

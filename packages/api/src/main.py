# This project was developed with assistance from AI tools.
"""FastAPI application entry point."""

import asyncio
import logging
import sys

# psycopg requires SelectorEventLoop on Windows (ProactorEventLoop is the default)
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
from starlette.exceptions import HTTPException as StarletteHTTPException

from .admin import setup_admin
from .agents.mcp_integration import init_mcp_client, shutdown_mcp_client
from .agents.mind_integration import init_mind_client, is_mind_available
from .agents.mind_integration import shutdown_mind_client as shutdown_mind_client
from .core.config import settings
from .inference.safety import log_safety_status
from .middleware.pii import PIIMaskingMiddleware
from .observability import init_mlflow_tracing, log_observability_status
from .routes import (
    admin,
    analytics,
    applications,
    audit,
    borrower_chat,
    borrower_workflow,
    ceo_chat,
    chat,
    closing,
    decisions,
    documents,
    health,
    hmda,
    loan_officer_chat,
    model_monitoring,
    public,
    underwriter_chat,
    underwriting,
    workflow,
)
from .schemas.error import ErrorResponse

logger = logging.getLogger(__name__)


async def _auto_seed() -> None:
    """Seed demo data on startup if not already seeded (or config hash changed)."""
    import logging

    from db.database import ComplianceSessionLocal, SessionLocal

    from .services.seed.seeder import seed_demo_data

    logger = logging.getLogger(__name__)
    try:
        async with SessionLocal() as session:
            async with ComplianceSessionLocal() as compliance_session:
                result = await seed_demo_data(session, compliance_session, force=False)
                if result.get("status") == "already_seeded":
                    logger.info("Demo data already seeded (hash: %s)", result.get("config_hash"))
                else:
                    logger.info("Demo data seeded: %s", result)
    except Exception:
        logger.warning("Auto-seed failed (non-fatal)", exc_info=True)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Application startup/shutdown lifecycle."""
    log_safety_status()
    init_mlflow_tracing()
    log_observability_status()
    from .services.conversation import get_conversation_service
    from .services.extraction import init_extraction_service
    from .services.storage import init_storage_service

    conversation_service = get_conversation_service()
    await conversation_service.initialize(settings.DATABASE_URL)
    if settings.S3_ENDPOINT:
        try:
            init_storage_service(settings)
        except Exception:
            logger.warning("S3 storage service unavailable", exc_info=True)
    init_extraction_service()
    await init_mcp_client(
        settings.MCP_RISK_SERVER_URL,
        predictive_model_url=settings.PREDICTIVE_MODEL_MCP_URL,
    )
    if settings.MIND_API_KEY:
        await init_mind_client(settings.MIND_MCP_URL, settings.MIND_API_KEY)
    else:
        logger.info("MIND_API_KEY not set -- MIND tools disabled")
    await _auto_seed()

    a2a_task = None
    if settings.KAGENTI_ENABLED:
        import asyncio

        from .a2a_server import run_all_a2a_servers

        logger.info("Kagenti A2A integration enabled -- starting A2A servers")
        a2a_task = asyncio.create_task(run_all_a2a_servers(), name="a2a-servers")

    yield

    if a2a_task and not a2a_task.done():
        a2a_task.cancel()
        try:
            await a2a_task
        except asyncio.CancelledError:
            pass
    await shutdown_mcp_client()
    await shutdown_mind_client()
    await conversation_service.shutdown()
    logger.info("Shutdown complete")


app = FastAPI(
    title=f"{settings.COMPANY_NAME} API",
    description=f"Multi-agent loan origination system for {settings.COMPANY_NAME}",
    version="0.1.0",
    lifespan=lifespan,
)

# Prometheus metrics instrumentation - exposes /metrics endpoint
Instrumentator().instrument(app).expose(app)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_HOSTS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# PII masking -- runs after CORS, masks JSON response bodies for CEO role
app.add_middleware(PIIMaskingMiddleware)

_HTTP_STATUS_TITLES: dict[int, str] = {
    400: "Bad Request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not Found",
    409: "Conflict",
    413: "Payload Too Large",
    422: "Unprocessable Entity",
    500: "Internal Server Error",
}


def _build_error(
    status_code: int, detail: str, request_id: str, instance: str = ""
) -> ErrorResponse:
    return ErrorResponse(
        type="about:blank",
        title=_HTTP_STATUS_TITLES.get(status_code, "Error"),
        status=status_code,
        detail=detail,
        request_id=request_id,
        instance=instance,
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Convert HTTPException to RFC 7807 Problem Details."""
    request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
    body = _build_error(
        exc.status_code, str(exc.detail), request_id, instance=str(request.url.path)
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=body.model_dump(),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Convert Pydantic validation errors to RFC 7807 Problem Details."""
    request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
    detail = (
        "Enter a valid username, password, and persona."
        if request.url.path == "/api/public/demo-signup"
        else str(exc.errors())
    )
    body = _build_error(422, detail, request_id, instance=str(request.url.path))
    return JSONResponse(status_code=422, content=body.model_dump())


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Catch-all for unhandled exceptions -- log and return 500."""
    request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
    logger.exception("Unhandled exception (request_id=%s)", request_id)
    body = _build_error(
        500, "An unexpected error occurred.", request_id, instance=str(request.url.path)
    )
    return JSONResponse(status_code=500, content=body.model_dump())


# Include routers
app.include_router(health.router, prefix="/health", tags=["health"])
app.include_router(public.router, prefix="/api/public", tags=["public"])
app.include_router(applications.router, prefix="/api/applications", tags=["applications"])
app.include_router(borrower_workflow.router, prefix="/api/applications", tags=["borrower-workflow"])
app.include_router(closing.router, prefix="/api/applications", tags=["closing"])
app.include_router(workflow.router, prefix="/api/workflow", tags=["workflow"])
app.include_router(chat.router, prefix="/api", tags=["chat"])
app.include_router(borrower_chat.router, prefix="/api", tags=["chat"])
app.include_router(loan_officer_chat.router, prefix="/api", tags=["chat"])
app.include_router(underwriter_chat.router, prefix="/api", tags=["chat"])
app.include_router(ceo_chat.router, prefix="/api", tags=["chat"])
app.include_router(decisions.router, prefix="/api/applications", tags=["decisions"])
app.include_router(documents.router, prefix="/api", tags=["documents"])
app.include_router(hmda.router, prefix="/api/hmda", tags=["hmda"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["analytics"])
app.include_router(model_monitoring.router, prefix="/api/analytics", tags=["analytics"])
app.include_router(audit.router, prefix="/api/audit", tags=["audit"])
app.include_router(underwriting.router, prefix="/api/applications", tags=["underwriting"])

# Setup SQLAdmin dashboard at /admin
setup_admin(app)


@app.get("/api/features")
async def feature_flags() -> dict[str, bool]:
    """Expose optional feature availability to the UI."""
    return {
        "predictive_model": settings.PREDICTIVE_MODEL_MCP_URL is not None,
        "kagenti_a2a": settings.KAGENTI_ENABLED,
        "mind": is_mind_available(),
    }


if settings.KAGENTI_ENABLED:
    from .a2a_server import AGENT_A2A_CONFIG

    @app.get("/.well-known/agent-card.json")
    async def agent_card_discovery():
        """Serve a combined A2A agent card for Kagenti discovery.

        Kagenti's AgentCard controller fetches from this endpoint (port 8000)
        to discover agents. The card's URL points to the A2A server port.
        """
        all_skills = []
        for cfg in AGENT_A2A_CONFIG.values():
            for skill in cfg["skills"]:
                all_skills.append(
                    {
                        "id": skill.id,
                        "name": skill.name,
                        "description": skill.description,
                        "tags": list(skill.tags),
                        "examples": list(skill.examples),
                    }
                )

        service_name = settings.KAGENTI_SERVICE_NAME
        return {
            "name": f"{settings.COMPANY_NAME} - Mortgage AI Agents",
            "description": (
                "Multi-agent mortgage lending system with 5 specialized agents: "
                "Public Assistant, Borrower Assistant, Loan Officer, Underwriter, "
                "and CEO Dashboard."
            ),
            "url": f"http://{service_name}:8000/",
            "version": "1.0.0",
            "capabilities": {"streaming": True},
            "defaultInputModes": ["text", "text/plain"],
            "defaultOutputModes": ["text", "text/plain"],
            "skills": all_skills,
        }


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint"""
    return {"message": f"Welcome to {settings.COMPANY_NAME} API"}

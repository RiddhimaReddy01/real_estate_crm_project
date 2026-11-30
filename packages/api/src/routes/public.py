# This project was developed with assistance from AI tools.
"""Public API routes -- no authentication required."""

from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, SecretStr

from ..core.config import settings
from ..schemas.calculator import AffordabilityRequest, AffordabilityResponse
from ..schemas.products import ProductInfo
from ..services.calculator import calculate_affordability as _calculate
from ..services.products import PRODUCTS

router = APIRouter()


class DemoSignup(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-z0-9][a-z0-9_.-]+$")
    password: SecretStr = Field(min_length=8, max_length=128)
    persona: Literal["borrower", "loan_officer", "underwriter", "ceo"]


def _demo_signup_configured() -> bool:
    password = settings.DEMO_SIGNUP_ADMIN_PASSWORD
    return bool(settings.DEMO_SIGNUP_ADMIN_USERNAME and password and password.get_secret_value())


@router.get("/demo-signup")
async def demo_signup_status() -> dict[str, bool]:
    return {
        "enabled": settings.DEMO_SIGNUP_ENABLED
        and not settings.AUTH_DISABLED
        and _demo_signup_configured()
    }


@router.post("/demo-signup", status_code=201)
async def create_demo_account(request: DemoSignup) -> Response:
    if not settings.DEMO_SIGNUP_ENABLED or settings.AUTH_DISABLED:
        raise HTTPException(404)

    admin_password = settings.DEMO_SIGNUP_ADMIN_PASSWORD
    if admin_password is None or not _demo_signup_configured():
        raise HTTPException(503, "Demo signup is unavailable.")

    realm = f"/admin/realms/{settings.KEYCLOAK_REALM}"
    async with httpx.AsyncClient(base_url=settings.KEYCLOAK_URL, timeout=10) as client:
        try:
            token = await client.post(
                "/realms/master/protocol/openid-connect/token",
                data={
                    "client_id": "admin-cli",
                    "grant_type": "password",
                    "username": settings.DEMO_SIGNUP_ADMIN_USERNAME,
                    "password": admin_password.get_secret_value(),
                },
            )
            token.raise_for_status()
            client.headers["Authorization"] = f"Bearer {token.json()['access_token']}"
            role = await client.get(f"{realm}/roles/{request.persona}")
            role.raise_for_status()
            created = await client.post(
                f"{realm}/users",
                json={
                    "username": request.username,
                    "email": f"{request.username}@signup.example.com",
                    "firstName": request.username,
                    "lastName": "Demo",
                    "enabled": False,
                    "credentials": [
                        {
                            "type": "password",
                            "value": request.password.get_secret_value(),
                            "temporary": False,
                        }
                    ],
                },
            )
            if created.status_code == 409:
                raise HTTPException(409, "That username is already taken.")
            created.raise_for_status()
            user_id = UUID(created.headers["Location"].rstrip("/").rsplit("/", 1)[-1])
            user_path = f"{realm}/users/{user_id}"
            try:
                mapping = await client.post(f"{user_path}/role-mappings/realm", json=[role.json()])
                mapping.raise_for_status()
                enabled = await client.put(user_path, json={"enabled": True})
                enabled.raise_for_status()
            except httpx.HTTPError:
                await client.delete(user_path)
                raise
        except (httpx.HTTPError, KeyError, ValueError):
            raise HTTPException(503, "Could not create the demo account. Try again.") from None
    return Response(status_code=201)


@router.get("/products", response_model=list[ProductInfo])
async def list_products() -> list[ProductInfo]:
    """Return available mortgage products. No authentication required."""
    return PRODUCTS


@router.post("/calculate-affordability", response_model=AffordabilityResponse)
async def calculate_affordability(req: AffordabilityRequest) -> AffordabilityResponse:
    """Estimate maximum loan amount and monthly payment."""
    return _calculate(req)

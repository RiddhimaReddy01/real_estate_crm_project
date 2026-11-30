"""Read staff assignments from the Keycloak realm."""

import httpx
from db.enums import UserRole
from fastapi import HTTPException
from pydantic import BaseModel

from ..core.config import settings


class StaffMember(BaseModel):
    id: str
    name: str


async def list_staff(role: UserRole) -> list[StaffMember]:
    if role not in {UserRole.LOAN_OFFICER, UserRole.UNDERWRITER}:
        raise HTTPException(404, "Staff role not found.")
    username = settings.STAFF_DIRECTORY_ADMIN_USERNAME
    password = settings.STAFF_DIRECTORY_ADMIN_PASSWORD
    if not username or password is None or not password.get_secret_value():
        raise HTTPException(503, "The staff directory is unavailable.")
    async with httpx.AsyncClient(base_url=settings.KEYCLOAK_URL, timeout=10) as client:
        try:
            response = await client.post(
                "/realms/master/protocol/openid-connect/token",
                data={
                    "client_id": "admin-cli",
                    "grant_type": "password",
                    "username": username,
                    "password": password.get_secret_value(),
                },
            )
            response.raise_for_status()
            client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
            members = []
            first = 0
            page_size = 100
            while True:
                response = await client.get(
                    f"/admin/realms/{settings.KEYCLOAK_REALM}/roles/{role.value}/users",
                    params={"first": first, "max": page_size},
                )
                response.raise_for_status()
                page = response.json()
                for entry in page:
                    if entry.get("enabled") is not True:
                        continue
                    name = " ".join(filter(None, [entry.get("firstName"), entry.get("lastName")]))
                    members.append(StaffMember(id=entry["id"], name=name or entry["username"]))
                if len(page) < page_size:
                    return sorted(members, key=lambda member: (member.name.casefold(), member.id))
                first += page_size
        except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError) as exc:
            raise HTTPException(503, "The staff directory is unavailable.") from exc


async def get_staff_member(role: UserRole, member_id: str) -> StaffMember:
    for member in await list_staff(role):
        if member.id == member_id:
            return member
    raise HTTPException(422, "Select an eligible staff member.")

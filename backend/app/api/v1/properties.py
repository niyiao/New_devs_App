from fastapi import APIRouter, Depends, HTTPException
from typing import Any, Dict

from ...core.auth import authenticate_request as get_current_user
from ...core.database_pool import db_pool
from ...models.auth import AuthenticatedUser

router = APIRouter()


@router.get("/properties")
async def list_properties(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> Dict[str, Any]:
    tenant_id = current_user.tenant_id
    if not tenant_id:
        raise HTTPException(status_code=403, detail="No tenant assigned")

    await db_pool.initialize()
    async with db_pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT id, name, timezone
            FROM properties
            WHERE tenant_id = $1
            ORDER BY id
            """,
            tenant_id,
        )

    items = [dict(row) for row in rows]
    return {"items": items, "total": len(items)}

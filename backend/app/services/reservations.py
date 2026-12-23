from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, Any, List
from zoneinfo import ZoneInfo


async def calculate_monthly_revenue(
    property_id: str,
    tenant_id: str,
    month: int,
    year: int,
    db_session=None,
) -> Decimal:
    """
    Calculates revenue for a specific month, using the property's local timezone
    for month boundaries. Revenue is attributed to the month of check-in.
    """
    if not 1 <= month <= 12:
        raise ValueError(f"month must be between 1 and 12, got {month}")

    async def _query(connection) -> Decimal:
        tz_row = await connection.fetchrow(
            """
            SELECT timezone
            FROM properties
            WHERE id = $1 AND tenant_id = $2
            """,
            property_id,
            tenant_id,
        )

        tz_name = (tz_row["timezone"] if tz_row else None) or "UTC"
        property_tz = ZoneInfo(tz_name)

        start_local = datetime(year, month, 1, tzinfo=property_tz)
        end_local = (
            datetime(year, month + 1, 1, tzinfo=property_tz)
            if month < 12
            else datetime(year + 1, 1, 1, tzinfo=property_tz)
        )

        # Compare timestamptz columns against UTC instants for local month boundaries.
        start_utc = start_local.astimezone(timezone.utc)
        end_utc = end_local.astimezone(timezone.utc)

        row = await connection.fetchrow(
            """
            SELECT SUM(total_amount) AS total
            FROM reservations
            WHERE property_id = $1
            AND tenant_id = $2
            AND check_in_date >= $3
            AND check_in_date < $4
            """,
            property_id,
            tenant_id,
            start_utc,
            end_utc,
        )

        if row is None or row["total"] is None:
            return Decimal("0")
        return Decimal(str(row["total"]))

    if db_session is not None:
        return await _query(db_session)

    from app.core.database_pool import db_pool
    await db_pool.initialize()
    if not db_pool.pool:
        raise RuntimeError("Database pool not available")
    async with db_pool.acquire() as connection:
        return await _query(connection)

async def calculate_total_revenue(property_id: str, tenant_id: str) -> Dict[str, Any]:
    """
    Aggregates revenue from database.
    """
    try:
        # Import database pool
        from app.core.database_pool import db_pool
        await db_pool.initialize()
        
        if db_pool.pool:
            async with db_pool.acquire() as connection:
                row = await connection.fetchrow(
                    """
                    SELECT
                        property_id,
                        SUM(total_amount) as total_revenue,
                        COUNT(*) as reservation_count
                    FROM reservations
                    WHERE property_id = $1 AND tenant_id = $2
                    GROUP BY property_id
                    """,
                    property_id,
                    tenant_id,
                )

                if row:
                    total_revenue = Decimal(str(row["total_revenue"]))
                    return {
                        "property_id": property_id,
                        "tenant_id": tenant_id,
                        "total": str(total_revenue),
                        "currency": "USD",
                        "count": row["reservation_count"],
                    }
                else:
                    # No reservations found for this property
                    return {
                        "property_id": property_id,
                        "tenant_id": tenant_id,
                        "total": "0.00",
                        "currency": "USD",
                        "count": 0,
                    }
        else:
            raise Exception("Database pool not available")
            
    except Exception as e:
        print(f"Database error for {property_id} (tenant: {tenant_id}): {e}")
        
        # Create property-specific mock data for testing when DB is unavailable
        # This ensures each property shows different figures
        mock_data = {
            'prop-001': {'total': '1000.00', 'count': 3},
            'prop-002': {'total': '4975.50', 'count': 4}, 
            'prop-003': {'total': '6100.50', 'count': 2},
            'prop-004': {'total': '1776.50', 'count': 4},
            'prop-005': {'total': '3256.00', 'count': 3}
        }
        
        mock_property_data = mock_data.get(property_id, {'total': '0.00', 'count': 0})
        
        return {
            "property_id": property_id,
            "tenant_id": tenant_id, 
            "total": mock_property_data['total'],
            "currency": "USD",
            "count": mock_property_data['count']
        }

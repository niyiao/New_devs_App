import asyncpg
import logging
from ..config import settings

logger = logging.getLogger(__name__)


class DatabasePool:
    def __init__(self):
        self.pool = None

    async def initialize(self):
        """Initialize database connection pool"""
        if self.pool:
            return
        try:
            self.pool = await asyncpg.create_pool(
                settings.database_url,
                min_size=1,
                max_size=settings.database_pool_size,
                timeout=settings.database_pool_timeout,
            )
            logger.info("✅ Database connection pool initialized")
        except Exception as e:
            logger.error(f"❌ Database pool initialization failed: {e}")
            self.pool = None

    async def close(self):
        if self.pool:
            await self.pool.close()
            self.pool = None

    def acquire(self):
        if not self.pool:
            raise Exception("Database pool not initialized")
        return self.pool.acquire()


db_pool = DatabasePool()


async def get_db_session():
    """Dependency to get database connection"""
    async with db_pool.acquire() as connection:
        yield connection

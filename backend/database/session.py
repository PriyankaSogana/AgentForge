"""
Asynchronous SQLAlchemy session management.
"""

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
)

from database.engine import engine


AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def get_db():
    """
    FastAPI dependency that provides a database session.

    The session is automatically closed after the request.
    """

    async with AsyncSessionLocal() as session:
        yield session
"""The in-memory repositories honor ``id_attribute`` the way the SQL ones do."""

from collections.abc import AsyncIterator, Iterator
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from advanced_alchemy.exceptions import NotFoundError
from advanced_alchemy.repository import SQLAlchemyAsyncRepository, SQLAlchemySyncRepository
from advanced_alchemy.repository.memory import SQLAlchemyAsyncMockRepository, SQLAlchemySyncMockRepository


class IdAttributeBase(DeclarativeBase):
    pass


class IdAttributeItem(IdAttributeBase):
    __tablename__ = "id_attribute_item"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    rank: Mapped[int]


class AsyncSqlRepo(SQLAlchemyAsyncRepository[IdAttributeItem]):
    model_type = IdAttributeItem


class SyncSqlRepo(SQLAlchemySyncRepository[IdAttributeItem]):
    model_type = IdAttributeItem


class AsyncMockRepo(SQLAlchemyAsyncMockRepository[IdAttributeItem]):
    model_type = IdAttributeItem


class SyncMockRepo(SQLAlchemySyncMockRepository[IdAttributeItem]):
    model_type = IdAttributeItem


def _items() -> list[IdAttributeItem]:
    return [IdAttributeItem(id=1, name="a", rank=1), IdAttributeItem(id=2, name="b", rank=2)]


@pytest.fixture
def sync_repos() -> Iterator[tuple[SyncSqlRepo, SyncMockRepo]]:
    engine = create_engine("sqlite://")
    IdAttributeBase.metadata.create_all(engine)
    SyncMockRepo.__database_clear__()
    with Session(engine) as session:
        sql_repo = SyncSqlRepo(session=session)
        mock_repo = SyncMockRepo(session=MagicMock(spec=Session, bind=MagicMock()))
        sql_repo.add_many(_items())
        mock_repo.add_many(_items())
        yield sql_repo, mock_repo
    SyncMockRepo.__database_clear__()
    engine.dispose()


@pytest.fixture
async def async_repos() -> AsyncIterator[tuple[AsyncSqlRepo, AsyncMockRepo]]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(IdAttributeBase.metadata.create_all)
    AsyncMockRepo.__database_clear__()
    async with AsyncSession(engine) as session:
        sql_repo = AsyncSqlRepo(session=session)
        mock_repo = AsyncMockRepo(session=AsyncMock(spec=AsyncSession, bind=MagicMock()))
        await sql_repo.add_many(_items())
        await mock_repo.add_many(_items())
        yield sql_repo, mock_repo
    AsyncMockRepo.__database_clear__()
    await engine.dispose()


async def test_async_id_attribute(async_repos: tuple[AsyncSqlRepo, AsyncMockRepo]) -> None:
    for repo in async_repos:
        assert (await repo.get("b", id_attribute="name")).id == 2
        found = await repo.get_or_none("b", id_attribute=IdAttributeItem.name)
        assert found is not None
        assert found.id == 2
        assert await repo.get_or_none("missing", id_attribute="name") is None
        with pytest.raises(NotFoundError):
            await repo.get("missing", id_attribute="name")

        updated = await repo.update(IdAttributeItem(name="b", rank=9), id_attribute="name")
        assert (updated.id, updated.rank) == (2, 9)

        assert (await repo.delete("b", id_attribute="name")).id == 2
        assert [item.id for item in await repo.get_many()] == [1]


def test_sync_id_attribute(sync_repos: tuple[SyncSqlRepo, SyncMockRepo]) -> None:
    for repo in sync_repos:
        assert repo.get("b", id_attribute="name").id == 2
        found = repo.get_or_none("b", id_attribute=IdAttributeItem.name)
        assert found is not None
        assert found.id == 2
        assert repo.get_or_none("missing", id_attribute="name") is None
        with pytest.raises(NotFoundError):
            repo.get("missing", id_attribute="name")

        updated = repo.update(IdAttributeItem(name="b", rank=9), id_attribute="name")
        assert (updated.id, updated.rank) == (2, 9)

        assert repo.delete("b", id_attribute="name").id == 2
        assert [item.id for item in repo.get_many()] == [1]

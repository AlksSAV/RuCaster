"""Sources API: CRUD источников (баз)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import get_current_user, get_optional_user
from app.core.security import hash_password
from app.db.models import SourceModel, UserModel
from app.db.schemas import SourceCreate, SourceFullResponse, SourceResponse
from app.db.session import get_session

router = APIRouter()


@router.get("", response_model=list[SourceResponse])
async def list_sources(
    session: AsyncSession = Depends(get_session),
    user: UserModel | None = Depends(get_optional_user),
) -> list[SourceResponse]:
    """Получить список всех источников."""
    stmt = select(SourceModel).order_by(SourceModel.mountpoint)
    result = await session.execute(stmt)
    sources = result.scalars().all()
    owner_id = user.id if user else None
    return [
        SourceResponse(
            id=s.id,
            mountpoint=s.mountpoint,
            connected=False,
            owner=s.owner_id,
            mine=(s.owner_id == owner_id),
            editable=(s.owner_id == owner_id),
        )
        for s in sources
    ]


@router.post("", response_model=SourceFullResponse, status_code=201)
async def create_source(
    req: SourceCreate,
    session: AsyncSession = Depends(get_session),
    user: UserModel = Depends(get_current_user),
) -> SourceFullResponse:
    """Создать новый источник (базу)."""
    owner_id = user.id

    stmt = select(SourceModel).where(SourceModel.mountpoint == req.mountpoint)
    if (await session.execute(stmt)).scalar_one_or_none():
        raise HTTPException(400, "mountpoint уже существует")

    # T-012: проверка квоты источников пользователя
    count_stmt = (
        select(func.count()).select_from(SourceModel).where(SourceModel.owner_id == user.id)
    )
    count = (await session.execute(count_stmt)).scalar_one()
    quota = user.quotas_sources or 0
    if count >= quota:
        raise HTTPException(
            403,
            f"превышена квота источников: {count}/{quota}",
        )

    source = SourceModel(
        id=str(uuid.uuid4()),
        mountpoint=req.mountpoint,
        password=hash_password(req.password),
        owner_id=owner_id,
    )
    session.add(source)
    await session.commit()
    await session.refresh(source)
    return SourceFullResponse(
        id=source.id,
        mountpoint=source.mountpoint,
        connected=False,
        owner=source.owner_id,
        mine=True,
        editable=True,
    )


@router.delete("/{mountpoint}")
async def delete_source(
    mountpoint: str,
    session: AsyncSession = Depends(get_session),
    user: UserModel = Depends(get_current_user),
) -> dict[str, bool]:
    """Удалить источник."""
    stmt = select(SourceModel).where(SourceModel.mountpoint == mountpoint)
    result = await session.execute(stmt)
    source = result.scalar_one_or_none()
    if not source:
        raise HTTPException(404, "источник не найден")

    # Право на удаление: только владелец источника или admin
    if source.owner_id != user.id and user.role != "admin":
        raise HTTPException(403, "нет доступа к чужому источнику")

    await session.delete(source)
    await session.commit()
    return {"ok": True}

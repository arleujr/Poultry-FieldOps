from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.auth.schemas import LoginRequest, RefreshRequest, TokenResponse, UserProfile
from poultry_fieldops.config import get_settings
from poultry_fieldops.context import AuthContext
from poultry_fieldops.database import get_session
from poultry_fieldops.dependencies import get_auth_context
from poultry_fieldops.models import RefreshToken, Role, User, UserRole
from poultry_fieldops.security import (
    create_access_token,
    create_refresh_token,
    refresh_token_hash,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest, session: AsyncSession = Depends(get_session)
) -> TokenResponse:
    user = await session.scalar(
        select(User).where(User.email == payload.email, User.active.is_(True))
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciais inválidas."
        )
    refresh_value = create_refresh_token()
    session.add(
        RefreshToken(
            organization_id=user.organization_id,
            user_id=user.id,
            token_hash=refresh_token_hash(refresh_value),
            expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days),
        )
    )
    await session.commit()
    return TokenResponse(
        access_token=create_access_token(
            user_id=user.id,
            organization_id=user.organization_id,
            token_version=user.token_version,
        ),
        refresh_token=refresh_value,
        expires_in=settings.access_token_minutes * 60,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    payload: RefreshRequest, session: AsyncSession = Depends(get_session)
) -> TokenResponse:
    now = datetime.now(UTC)
    token = await session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == refresh_token_hash(payload.refresh_token),
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > now,
        )
    )
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token inválido."
        )
    user = await session.scalar(
        select(User).where(User.id == token.user_id, User.organization_id == token.organization_id)
    )
    if user is None or not user.active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário inativo.")
    token.revoked_at = now
    refresh_value = create_refresh_token()
    session.add(
        RefreshToken(
            organization_id=user.organization_id,
            user_id=user.id,
            token_hash=refresh_token_hash(refresh_value),
            expires_at=now + timedelta(days=settings.refresh_token_days),
        )
    )
    await session.commit()
    return TokenResponse(
        access_token=create_access_token(
            user_id=user.id,
            organization_id=user.organization_id,
            token_version=user.token_version,
        ),
        refresh_token=refresh_value,
        expires_in=settings.access_token_minutes * 60,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(payload: RefreshRequest, session: AsyncSession = Depends(get_session)) -> None:
    token = await session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == refresh_token_hash(payload.refresh_token),
            RefreshToken.revoked_at.is_(None),
        )
    )
    if token is not None:
        token.revoked_at = datetime.now(UTC)
        await session.commit()


@router.get("/me", response_model=UserProfile)
async def me(
    context: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> UserProfile:
    user = await session.get(User, context.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado.")
    roles = list(
        (
            await session.scalars(
                select(Role.code)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(
                    UserRole.user_id == user.id, UserRole.organization_id == context.organization_id
                )
            )
        ).all()
    )
    return UserProfile(
        id=user.id,
        organization_id=user.organization_id,
        team_id=user.team_id,
        full_name=user.full_name,
        email=user.email,
        roles=roles,
    )

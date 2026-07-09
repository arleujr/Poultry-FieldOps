"""Build authorization contexts for authenticated and channel-identified users."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poultry_fieldops.context import AuthContext
from poultry_fieldops.models import Role, User, UserFarmAssignment, UserRole


async def build_user_context(session: AsyncSession, user: User) -> AuthContext:
    role_codes = set(
        (
            await session.scalars(
                select(Role.code)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(
                    UserRole.user_id == user.id,
                    UserRole.organization_id == user.organization_id,
                )
            )
        ).all()
    )
    farm_ids = set(
        (
            await session.scalars(
                select(UserFarmAssignment.farm_id).where(
                    UserFarmAssignment.user_id == user.id,
                    UserFarmAssignment.organization_id == user.organization_id,
                )
            )
        ).all()
    )
    return AuthContext(
        user_id=user.id,
        organization_id=user.organization_id,
        team_id=user.team_id,
        roles=frozenset(role_codes),
        farm_ids=frozenset(farm_ids),
    )

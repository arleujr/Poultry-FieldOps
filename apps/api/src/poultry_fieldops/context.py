import uuid
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AuthContext:
    user_id: uuid.UUID
    organization_id: uuid.UUID
    team_id: uuid.UUID | None
    roles: frozenset[str]
    farm_ids: frozenset[uuid.UUID]

    def has_any_role(self, *roles: str) -> bool:
        return bool(self.roles.intersection(roles))

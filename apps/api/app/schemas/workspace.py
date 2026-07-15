import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class WorkspaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    logo_url: str | None = None
    plan: str
    role: str | None = None


class MemberOut(BaseModel):
    id: uuid.UUID  # WorkspaceMember id
    user_id: uuid.UUID
    email: str
    full_name: str
    role: str
    created_at: datetime


class AddMemberRequest(BaseModel):
    email: EmailStr
    role: str = "member"


class UpdateMemberRoleRequest(BaseModel):
    role: str

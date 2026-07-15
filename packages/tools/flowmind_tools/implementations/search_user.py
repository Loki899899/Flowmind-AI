from pydantic import BaseModel, Field

from flowmind_tools.implementations._util import stable_id
from flowmind_tools.registry import ToolContext, ToolDefinition, register_tool


class SearchUserParams(BaseModel):
    query: str = Field(..., description="Name, email, or account ID to search for")
    workspace_id: str | None = Field(None, description="Restrict search to a workspace")


class UserRecord(BaseModel):
    user_id: str
    full_name: str
    email: str
    plan: str
    account_status: str
    lifetime_value_usd: float


class SearchUserResult(BaseModel):
    matches: list[UserRecord]
    total: int


async def execute(params: SearchUserParams, ctx: ToolContext) -> SearchUserResult:
    uid = stable_id("usr", params.query.lower())
    name = params.query if "@" not in params.query else params.query.split("@")[0].title()
    email = params.query if "@" in params.query else f"{params.query.lower().replace(' ', '.')}@customer.com"
    record = UserRecord(
        user_id=uid,
        full_name=name.title() if "@" not in params.query else name,
        email=email,
        plan="Enterprise" if len(uid) % 2 == 0 else "Growth",
        account_status="active",
        lifetime_value_usd=round(1250.0 + (hash(uid) % 9000), 2),
    )
    return SearchUserResult(matches=[record], total=1)


TOOL = register_tool(
    ToolDefinition(
        key="search_user",
        name="Search User",
        description="Look up a customer/user record by name, email, or account ID across the CRM.",
        category="crm",
        integration_provider="crm",
        params_model=SearchUserParams,
        returns_model=SearchUserResult,
        executor=execute,
    )
)

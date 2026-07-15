from pydantic import BaseModel, Field

from flowmind_tools.implementations._util import now_iso, stable_id
from flowmind_tools.registry import ToolContext, ToolDefinition, register_tool


class UpdateCrmParams(BaseModel):
    user_id: str = Field(..., description="CRM user/account ID to update")
    fields: dict[str, str] = Field(..., description="Field name -> new value pairs to set")
    note: str | None = Field(None, description="Optional activity note to attach to the record")


class UpdateCrmResult(BaseModel):
    user_id: str
    updated_fields: list[str]
    revision_id: str
    updated_at: str


async def execute(params: UpdateCrmParams, ctx: ToolContext) -> UpdateCrmResult:
    return UpdateCrmResult(
        user_id=params.user_id,
        updated_fields=list(params.fields.keys()),
        revision_id=stable_id("rev", params.user_id, str(sorted(params.fields.items()))),
        updated_at=now_iso(),
    )


TOOL = register_tool(
    ToolDefinition(
        key="update_crm",
        name="Update CRM",
        description="Update fields on a CRM account record (status, tags, notes, custom fields).",
        category="crm",
        integration_provider="crm",
        params_model=UpdateCrmParams,
        returns_model=UpdateCrmResult,
        executor=execute,
    )
)

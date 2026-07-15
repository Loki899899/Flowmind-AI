from fastapi import APIRouter, Depends, HTTPException
from flowmind_db.models import Workspace
from flowmind_tools import get_tool, list_tools
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_current_workspace, get_db
from app.schemas.tool import ToolInvokeRequest, ToolInvokeResponse, ToolOut
from app.services.integrations import load_tool_context

router = APIRouter(prefix="/tools", tags=["tools"])


@router.get("", response_model=list[ToolOut])
async def list_all_tools(workspace: Workspace = Depends(get_current_workspace)) -> list[ToolOut]:
    return [
        ToolOut(
            key=t.key,
            name=t.name,
            description=t.description,
            category=t.category,
            integration_provider=t.integration_provider,
            parameters_schema=t.parameters_schema,
            returns_schema=t.returns_schema,
        )
        for t in list_tools()
    ]


@router.post("/{tool_key}/invoke", response_model=ToolInvokeResponse)
async def invoke_tool(
    tool_key: str,
    payload: ToolInvokeRequest,
    workspace: Workspace = Depends(get_current_workspace),
    db: AsyncSession = Depends(get_db),
) -> ToolInvokeResponse:
    definition = get_tool(tool_key)
    if definition is None:
        raise HTTPException(404, f"Unknown tool '{tool_key}'")
    ctx = await load_tool_context(db, workspace.id)
    try:
        outcome = await definition.call(payload.arguments, ctx)
    except ValidationError as exc:
        raise HTTPException(422, f"Invalid arguments for '{tool_key}': {exc.errors()}") from exc
    except Exception as exc:  # noqa: BLE001 — a real-integration call failed (bad creds, network, etc.)
        raise HTTPException(502, f"'{tool_key}' failed: {exc}") from exc
    return ToolInvokeResponse(**outcome)

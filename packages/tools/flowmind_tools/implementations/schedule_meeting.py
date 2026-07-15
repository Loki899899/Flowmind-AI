from pydantic import BaseModel, Field

from flowmind_tools.implementations._util import future_iso, stable_id
from flowmind_tools.registry import ToolContext, ToolDefinition, register_tool


class ScheduleMeetingParams(BaseModel):
    title: str
    attendee_emails: list[str] = Field(..., min_length=1)
    duration_minutes: int = 30
    starts_in_minutes: int = Field(60, description="Offset from now for the proposed slot")


class ScheduleMeetingResult(BaseModel):
    event_id: str
    title: str
    starts_at: str
    ends_at: str
    meeting_url: str
    attendees: list[str]


async def execute(params: ScheduleMeetingParams, ctx: ToolContext) -> ScheduleMeetingResult:
    event_id = stable_id("evt", params.title, ",".join(params.attendee_emails))
    return ScheduleMeetingResult(
        event_id=event_id,
        title=params.title,
        starts_at=future_iso(params.starts_in_minutes),
        ends_at=future_iso(params.starts_in_minutes + params.duration_minutes),
        meeting_url=f"https://meet.flowmind.local/{event_id}",
        attendees=params.attendee_emails,
    )


TOOL = register_tool(
    ToolDefinition(
        key="schedule_meeting",
        name="Schedule Meeting",
        description="Create a calendar event and send invites to the given attendees.",
        category="calendar",
        integration_provider="calendar",
        params_model=ScheduleMeetingParams,
        returns_model=ScheduleMeetingResult,
        executor=execute,
    )
)

from typing import Literal

from pydantic import BaseModel, Field

from flowmind_tools.implementations._util import now_iso, stable_id
from flowmind_tools.registry import ToolContext, ToolDefinition, register_tool


class GenerateReportParams(BaseModel):
    report_type: Literal["workflow_summary", "ticket_volume", "usage", "cost"] = "workflow_summary"
    period_days: int = Field(7, ge=1, le=365)


class GenerateReportResult(BaseModel):
    report_id: str
    report_type: str
    period_days: int
    summary: str
    url: str
    generated_at: str


_SUMMARIES = {
    "workflow_summary": "42 workflows executed, 96% success rate, median latency 1.8s.",
    "ticket_volume": "128 tickets created, 34 high priority, avg resolution 6.2h.",
    "usage": "1.2M tokens consumed across 5 LLM-backed workflows, $18.40 estimated spend.",
    "cost": "Total AI spend $18.40 this period, 62% attributed to the Retriever + Reasoning agents.",
}


async def execute(params: GenerateReportParams, ctx: ToolContext) -> GenerateReportResult:
    report_id = stable_id("rpt", params.report_type, str(params.period_days))
    return GenerateReportResult(
        report_id=report_id,
        report_type=params.report_type,
        period_days=params.period_days,
        summary=_SUMMARIES[params.report_type],
        url=f"https://analytics.flowmind.local/reports/{report_id}",
        generated_at=now_iso(),
    )


TOOL = register_tool(
    ToolDefinition(
        key="generate_report",
        name="Generate Report",
        description="Produce a summarized analytics report over workflows, tickets, usage, or cost.",
        category="reporting",
        integration_provider=None,
        params_model=GenerateReportParams,
        returns_model=GenerateReportResult,
        executor=execute,
    )
)

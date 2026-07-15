from pydantic import BaseModel


class DashboardMetrics(BaseModel):
    workflow_count: int
    events_today: int
    tokens_consumed_today: int
    avg_latency_ms: float
    active_integrations: int
    success_rate: float


class TimeseriesPoint(BaseModel):
    label: str
    value: float


class TimeseriesSeries(BaseModel):
    name: str
    points: list[TimeseriesPoint]


class AnalyticsOverview(BaseModel):
    executions_over_time: list[TimeseriesPoint]
    model_usage: list[TimeseriesPoint]
    latency_by_day: list[TimeseriesPoint]
    success_rate_by_day: list[TimeseriesPoint]
    tool_usage: list[TimeseriesPoint]
    top_integrations: list[TimeseriesPoint]

from __future__ import annotations

import uuid

from sqlalchemy import JSON, Boolean, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from flowmind_db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from flowmind_db.enums import ToolCategory


class Tool(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Registry of callable tools exposed to agents, with JSON-schema params."""

    __tablename__ = "tools"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    key: Mapped[str] = mapped_column(String(128), nullable=False)  # e.g. "create_ticket"
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(1024), nullable=False)
    category: Mapped[ToolCategory] = mapped_column(nullable=False)
    integration_provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    parameters_schema: Mapped[dict] = mapped_column(JSON, nullable=False)  # JSON Schema
    returns_schema: Mapped[dict] = mapped_column(JSON, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ToolCall(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Log of every tool invocation made by an agent during execution."""

    __tablename__ = "tool_calls"

    execution_step_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("execution_steps.id", ondelete="CASCADE"), nullable=False
    )
    tool_key: Mapped[str] = mapped_column(String(128), nullable=False)
    arguments: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    success: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(nullable=True)

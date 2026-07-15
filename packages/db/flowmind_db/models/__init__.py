"""Import every model module so SQLAlchemy's declarative registry can
resolve string-based relationship() forward references, and so
`Base.metadata.create_all` / Alembic autogenerate see the full schema."""
from flowmind_db.models.evaluation import Evaluation
from flowmind_db.models.event import AuditLog, Event
from flowmind_db.models.execution import ExecutionStep, WorkflowExecution
from flowmind_db.models.integration import Integration
from flowmind_db.models.knowledge import Embedding, KnowledgeDocument
from flowmind_db.models.message import Conversation, Message
from flowmind_db.models.prompt import Prompt, PromptVersion
from flowmind_db.models.tool import Tool, ToolCall
from flowmind_db.models.user import User, Workspace, WorkspaceMember
from flowmind_db.models.workflow import Workflow, WorkflowEdge, WorkflowNode

__all__ = [
    "User",
    "Workspace",
    "WorkspaceMember",
    "Integration",
    "Workflow",
    "WorkflowNode",
    "WorkflowEdge",
    "WorkflowExecution",
    "ExecutionStep",
    "Conversation",
    "Message",
    "Prompt",
    "PromptVersion",
    "Event",
    "AuditLog",
    "KnowledgeDocument",
    "Embedding",
    "Tool",
    "ToolCall",
    "Evaluation",
]

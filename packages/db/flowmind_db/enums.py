"""Shared enums used across ORM models and API schemas."""
import enum


class UserRole(str, enum.Enum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


class IntegrationProvider(str, enum.Enum):
    GMAIL = "gmail"
    SLACK = "slack"
    JIRA = "jira"
    CRM = "crm"
    POSTGRES = "postgres"
    REST_API = "rest_api"
    WEBHOOK = "webhook"
    ZENDESK = "zendesk"
    CALENDAR = "calendar"
    BILLING = "billing"


class IntegrationStatus(str, enum.Enum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"


class WorkflowStatus(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    ARCHIVED = "archived"


class NodeType(str, enum.Enum):
    TRIGGER = "trigger"
    WEBHOOK = "webhook"
    LLM = "llm"
    CONDITION = "condition"
    TOOL = "tool"
    DATABASE = "database"
    EMAIL = "email"
    SLACK = "slack"
    HUMAN_APPROVAL = "human_approval"
    LOOP = "loop"
    DELAY = "delay"
    OUTPUT = "output"


class ExecutionStatus(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    WAITING_APPROVAL = "waiting_approval"


class StepStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"
    RETRYING = "retrying"


class MessageRole(str, enum.Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"
    AGENT = "agent"


class EventType(str, enum.Enum):
    WORKFLOW_CREATED = "workflow.created"
    WORKFLOW_EXECUTED = "workflow.executed"
    WORKFLOW_UPDATED = "workflow.updated"
    TICKET_CREATED = "ticket.created"
    EMAIL_SENT = "email.sent"
    CRM_UPDATED = "crm.updated"
    INTEGRATION_CONNECTED = "integration.connected"
    INTEGRATION_DISCONNECTED = "integration.disconnected"
    USER_LOGGEDIN = "user.loggedin"
    DOCUMENT_INDEXED = "document.indexed"
    APPROVAL_REQUESTED = "approval.requested"
    APPROVAL_GRANTED = "approval.granted"


class AgentRole(str, enum.Enum):
    PLANNER = "planner"
    RETRIEVER = "retriever"
    REASONING = "reasoning"
    TOOL_EXECUTOR = "tool_executor"
    REVIEWER = "reviewer"
    RESPONSE_GENERATOR = "response_generator"
    MEMORY = "memory"


class ToolCategory(str, enum.Enum):
    CRM = "crm"
    TICKETING = "ticketing"
    EMAIL = "email"
    CALENDAR = "calendar"
    BILLING = "billing"
    KNOWLEDGE = "knowledge"
    REPORTING = "reporting"
    USER_MANAGEMENT = "user_management"

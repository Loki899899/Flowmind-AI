"""Importing this module registers every built-in tool with the registry."""
from flowmind_tools.implementations import (  # noqa: F401
    create_invoice,
    create_jira_ticket,
    create_ticket,
    create_zendesk_ticket,
    generate_report,
    schedule_meeting,
    search_documentation,
    search_user,
    send_email,
    send_slack_message,
    update_crm,
)

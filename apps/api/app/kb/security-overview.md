# Security Overview

## Data isolation

Every table in FlowMind AI is scoped by workspace_id, and all API queries
are filtered by the authenticated user's workspace membership. Cross-
workspace data access is not possible through the standard API surface.

## Credential storage

Integration credentials (API keys, OAuth tokens) are stored in the
integration's config field. In production deployments this field should be
encrypted at rest using a KMS-backed envelope key; the open-source build
stores it as-is for simplicity and should not be used to store real
production credentials without adding encryption.

## Audit logging

All destructive or configuration-changing actions (deleting a workflow,
disconnecting an integration, rolling back a prompt) are recorded in the
audit log with the acting user, timestamp, and affected resource.

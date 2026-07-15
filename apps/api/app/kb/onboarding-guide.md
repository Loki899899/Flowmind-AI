# Onboarding Guide

## Getting started

New workspaces should connect at least one CRM and one ticketing integration
before activating workflows. This ensures the Reasoning Agent has somewhere
to write escalations and the Tool Executor has a ticketing system to file
against.

## Recommended first workflow

We recommend starting with the "Customer Complaint Triage" template, which
wires a webhook trigger through the full agent pipeline (Planner, Retriever,
Reasoning, Tool Executor, Reviewer, Response Generator, Memory) and ends
with a Slack notification plus an email reply.

## Inviting teammates

Workspace owners can invite teammates from Settings > Members. Roles are
Owner, Admin, Member, and Viewer. Only Owners and Admins can modify
integrations or publish workflow changes to production.

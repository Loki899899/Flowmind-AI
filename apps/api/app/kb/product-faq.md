# Product FAQ

## What is FlowMind AI?

FlowMind AI is an enterprise workflow and integration platform that connects
business systems (CRM, ticketing, email, calendar, billing, knowledge base)
and automates work using a multi-agent AI pipeline instead of static
if-this-then-that rules.

## How is this different from a chatbot?

FlowMind AI is event-driven and tool-using: workflows are triggered by
webhooks or schedules, and a graph of specialized agents (Planner,
Retriever, Reasoning, Tool Executor, Reviewer, Response Generator, Memory)
plans, retrieves context, calls real tools, and reviews its own output
before responding — closer to an autonomous operations team than a chat
window.

## Can workflows call external APIs?

Yes. The REST API and Webhook node types allow a workflow to call arbitrary
authenticated endpoints, and results can be piped into downstream LLM or
condition nodes.

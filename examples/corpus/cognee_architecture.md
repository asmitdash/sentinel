# Cognee OSS architecture

Cognee OSS is an ECL (Extract, Cognify, Load) pipeline. It replaces
traditional RAG with a hybrid of vector search, graph databases, and
LLM-powered entity extraction.

## Requirements

Python 3.10 through 3.14 is supported.

## Default databases

Out of the box, Cognee OSS runs entirely on file-based storage:

- Relational metadata store: SQLite
- Vector store: LanceDB
- Graph store: Kuzu (formerly Ladybug in older docs — the OSS default
  graph engine is now Kuzu)

No external services are needed for a working local install.

## LLM providers

Cognee supports OpenAI (default), Azure OpenAI, Google Gemini, Anthropic
Claude, AWS Bedrock, Ollama, LM Studio, and any OpenAI-compatible
custom endpoint. The provider is selected via `LLM_PROVIDER` and
`LLM_MODEL`.

When configured for AWS Bedrock, credentials come from the standard
`AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` / `AWS_REGION` env vars.

## Pipelines

All data flows through task-based pipelines. Tasks are composable: they
run sequentially or in parallel, and can be swapped or extended.
Examples of built-in tasks include `classify_documents`,
`extract_graph_from_data`, and `add_data_points`.

## Multi-tenant access control

Cognee supports a User → Dataset → Data hierarchy with per-dataset
permissions. Access control is toggled via
`ENABLE_BACKEND_ACCESS_CONTROL`. When enabled, each user + dataset
combination can be routed to isolated graph and vector databases.

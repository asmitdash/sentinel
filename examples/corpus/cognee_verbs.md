# Cognee's four core verbs

Cognee OSS exposes four verbs as its primary API surface:

## remember()

`remember()` ingests data — text, files, or streams — into a knowledge
graph. Under the hood it runs `add()` (write raw records) followed by
`cognify()` (LLM-driven entity + relationship extraction). By default
the entities and relationships get stored across three databases: a
relational metadata store, a vector store for semantic retrieval, and a
graph store for structural traversal. In the default OSS deployment
these are SQLite, LanceDB, and Kuzu respectively.

## recall()

`recall()` searches the knowledge graph. It supports multiple search
strategies, controlled by the `query_type` parameter: `GRAPH_COMPLETION`
(the default), `GRAPH_COMPLETION_COT` (chain-of-thought reasoning over
the graph), `TRIPLET_COMPLETION` (subject-predicate-object retrieval),
`CHUNKS` (raw vector similarity), and `CODING_RULES` (code-specific
rules). When `include_references=True` is set, every result carries
inline references pointing back to the source chunks.

## improve()

`improve()` enriches an existing graph. It runs additional passes:
feedback weights from user ratings, session Q&A persistence, agent
trace persistence, distillation of session learnings into curated
lessons, triplet-embedding extraction, and — when `build_global_context_index=True`
— a global context index over the graph's text summaries.

## forget()

`forget()` removes data from the graph. It can target a single data
item (`data_id`), an entire dataset (`dataset` or `dataset_id`), or the
whole user's data (`everything=True`). A `memory_only=True` flag deletes
only graph + vector artifacts while preserving raw files, so a dataset
can be re-cognified with different settings without re-uploading.

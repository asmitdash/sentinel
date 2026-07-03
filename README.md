# Anti-Hallucination Sentinel

**Every claim gets a receipt or gets redacted.**

Sentinel wraps any LLM API call and any browser LLM chat, splits the
answer into individual claims, runs each claim through your Cognee
knowledge base, and:

- **Grounded** claims get an inline `[source]` citation
- **Ungrounded** claims get flagged `[UNVERIFIED]` — or redacted, per config
- The final response is painted with green / yellow / red confidence badges

## Ships in two forms

1. **Python wrapper** — `sentinel/wrap.py`. Drops into any code doing
   `openai.chat.completions.create(...)`, `anthropic.messages.create(...)`,
   or a Bedrock InvokeModel call. Returns a `SentinelResponse` with the
   redacted text, the claims, and the citation table.

2. **Browser extension** — `browser_extension/`. Chrome/Firefox MV3
   extension that watches ChatGPT.com and Claude.ai, tags every sentence
   in the reply with a colored badge, and shows a citation drawer on
   hover.

Both share the same `sentinel.core` pipeline:

```
LLM response  ──►  claim_extractor.py  ──►  recall each claim
              ◄──  redactor.py         ◄──  color + cite + strip
```

## The 4 verbs, wired

| Verb | When |
| --- | --- |
| `remember()` | You ingest the source-of-truth corpus (docs, wiki, tickets, product FAQ). One-time per corpus, then incremental. |
| `recall()` | Every LLM response fires N recall()s — one per extracted claim, with `include_references=True`. |
| `improve()` | Sentinel learns which sources tend to be reliable; weights fed back via feedback_score. |
| `forget()` | "This doc is outdated" → the doc's `data_id` is purged from the graph. |

## Modes

- `STRICT` — ungrounded claims are removed entirely, replaced with `[REDACTED]`.
- `ANNOTATE` — ungrounded claims kept, tagged `[UNVERIFIED]`.
- `HIDE` — ungrounded claims silently dropped (dangerous — use for logs, not user output).

Default is `ANNOTATE`.

## OSS vs Cloud

- **OSS (this repo)** — wrap Ollama or Bedrock. Knowledge base lives in local
  Cognee OSS at `http://localhost:8000`. Nothing leaves the machine.
- **Cloud** — company corpus in Cognee Cloud; every employee's Sentinel
  queries the shared graph. One truth source, whole org benefits.

## Layout

```
sentinel/
├── sentinel/
│   ├── core.py            # SentinelPipeline — the extract → verify → redact chain
│   ├── claim_extractor.py # Sentence → claims (Opus 4.7 on Bedrock)
│   ├── redactor.py        # Merge claim verdicts back into final text
│   ├── cognee_client.py   # Shared Cognee HTTP client (mirrors codex-prime)
│   ├── ingest.py          # Corpus ingestion CLI
│   ├── server.py          # FastAPI: /wrap (JSON in, JSON out) + demo UI
│   └── webui/             # Side-by-side raw-vs-Sentinel demo (single HTML)
├── browser_extension/
│   ├── manifest.json      # MV3
│   ├── content.js         # DOM observer for ChatGPT / Claude.ai
│   ├── background.js      # Talks to the local /wrap endpoint
│   └── styles.css         # Green/yellow/red badge palette
├── examples/
│   ├── corpus/            # Seed docs (Cognee company FAQ pastiche)
│   └── prompts.txt        # Demo questions
└── tests/
    └── smoke.py
```

## Setup

```bash
cd D:\codezzz\Claude\sentinel
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt

# 1. Seed the corpus
python -m sentinel.ingest --dir examples/corpus --dataset sentinel_demo

# 2. Run the wrap server (localhost:7311)
python -m sentinel.server

# 3. Open the demo UI
start http://localhost:7311/
```

## Cognee OSS patches applied

See [codex-prime README § "Cognee OSS patches applied"](../codex-prime/README.md#cognee-oss-patches-applied) — the same three patches (`functools.partial` binding + `response_model=str` shortcut + `LLM_INSTRUCTOR_MODE=anthropic_json` + botocore/s3fs upgrade) unblock Sentinel's `remember → recall` loop.

Verified live: Sentinel correctly labels three claims — "Cognee's default OSS databases are SQLite, LanceDB, and Kuzu" and "Cognee supports AWS Bedrock as an LLM provider" turn green (grounded), and "Cognee was founded by Sam Altman in 2019" turns red (unverified) with a citation from the actual corpus.

## Env

```
COGNEE_URL=http://localhost:8000
SENTINEL_DATASET=sentinel_demo
SENTINEL_MODE=ANNOTATE
AWS_REGION=ap-south-1
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
BEDROCK_MODEL=global.anthropic.claude-opus-4-7
```

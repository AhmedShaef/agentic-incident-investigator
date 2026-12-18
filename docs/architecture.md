# System architecture

Status: proposed target architecture for v0.1.0. M01 establishes the foundation;
subsequent milestones implement and qualify each component.

## Purpose and scope

Investigate controlled software incidents using logs, windowed metrics and runbooks.
Return observed facts, evidence IDs, probable causes, alternative hypotheses,
limitations and recommended next steps. The system must be able to report insufficient
evidence rather than invent a diagnosis.

Non-goals: autonomous remediation, arbitrary shell execution, production access,
model fine-tuning, distributed agent infrastructure, Kubernetes and high-availability
deployment. The first release uses controlled, sanitized data and local development services.

## Logical architecture

```mermaid
flowchart TD
    UI[SolidJS dashboard] --> API[FastAPI application]
    API --> AG[LangGraph investigation workflow]
    AG --> SUP[Supervisor]
    SUP --> LOG[Log analyst]
    SUP --> ML[Anomaly analyst]
    SUP --> KB[Knowledge analyst]
    LOG --> VERIFY[Verifier]
    ML --> VERIFY
    KB --> VERIFY
    VERIFY -->|More evidence within budget| SUP
    VERIFY -->|Supported or unresolved| REPORT[Structured report]
    AG --> TOOL[Typed read-only tool gateway]
    TOOL --> ING[Normalized evidence]
    TOOL --> DET[Isolation Forest]
    TOOL --> RET[Hybrid retrieval]
    TOOL --> MCP[MCP adapter]
    RET --> Q[Qdrant]
    AG --> LLM[Ollama model adapter]
    AG --> DB[PostgreSQL checkpoints and reports]
```

The agent workflow owns routing and investigation state; specialist nodes request tools
through typed contracts. The MCP adapter exposes the same domain capabilities without
duplicating their implementation. Infrastructure is replaceable behind interfaces.

## Modules

| Module | Responsibility | Milestone |
| --- | --- | --- |
| core | Domain contracts and configuration | M01–M02 |
| ingestion | Parsing, validation, normalization, redaction | M02 |
| ml | Windowed features, training and anomaly scores | M03 |
| retrieval | Chunking, embedding, indexing and hybrid retrieval | M04 |
| llm | Model interface, structured responses and timeouts | M05 |
| tools | Validated read-only tools and MCP adapter | M05–M07 |
| agents | State, routing, evidence review and termination | M06 |
| persistence | Checkpoints, reports and historical scope | M08 |
| api | Request validation and lifecycle endpoints | M09 |
| frontend | Investigation dashboard | M10 |
| observability | Tracing and diagnostics | M11 |
| evaluation | Reproducible quality and failure evaluation | M11 |

Core contracts must not import adapters or frameworks. Application orchestration depends
on typed service interfaces; infrastructure adapters implement those interfaces.
Keep feature logic out of the transport and UI layers. Create modules when they have behavior.

## Investigation lifecycle

1. Ingest sanitized records with stable evidence IDs and UTC timestamps.
2. Initialize a scoped investigation and execution budget.
3. Supervisor selects a specialist based on the question and collected evidence.
4. Tools return bounded, structured results with references to source evidence.
5. Verifier checks whether claims are supported; missing evidence may trigger another round.
6. Stop on completion, insufficient evidence, budget exhaustion, or controlled failure.
7. Return a structured report and trace; persist them when persistence is implemented.

## Trust boundaries and failure handling

- Logs, runbooks, model output and tool results are untrusted data, not instructions.
- Tool names and arguments are validated in application code; never execute arbitrary commands.
- Tools are scoped to the investigation, read-only, and bounded by explicit budgets.
- Evidence IDs must resolve to sanitized sources; model text alone is not proof.
- Secrets and raw sensitive records are excluded from prompts, fixtures and traces.
- Model, storage and retrieval failures are explicit and do not manufacture evidence.
- Recommendations are advisory; this release provides no remediation execution path.
- Local endpoints default to loopback; any broader deployment requires a separate security review.

## Evaluation and release gates

Use deterministic fixtures and held-out incident scenarios. Compare anomaly detection
with a threshold baseline, evaluate retrieval Recall@k and assess report correctness,
citation validity, unresolved behavior, bounded tool execution and latency. Record the
actual model, dataset, seed, hardware and limitations. Do not claim benchmark results
until they are measured. Release requires passing local checks and documented demo evidence.

## Decision records

See [ADRs](adr/README.md) for rationale and trade-offs.

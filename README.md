# Agentic Incident Investigator

An evidence-driven, multi-agent AI system for investigating software incidents.
The project combines planned classical anomaly detection, retrieval-augmented
generation (RAG), typed tool calling, and bounded agent orchestration.

**Status:** v0.1.0 development. The current implementation is the project foundation;
AI investigation, persistence, API and dashboard capabilities are planned, not yet available.
This is a portfolio/research MVP, not a production-ready incident response system.

## Planned capabilities

- Normalize application logs and retain stable evidence references.
- Detect anomalous service behavior with an evaluated ML baseline.
- Retrieve relevant logs and runbooks with hybrid search.
- Coordinate specialist agents and validate evidence-backed hypotheses.
- Produce auditable reports without executing remediation actions.

## Development quickstart

Requirements: Git, Python 3.12, and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/AhmedShaef/agentic-incident-investigator.git
cd agentic-incident-investigator
uv python install 3.12
uv sync --locked
uv run --locked python scripts/check.py
```

In PyCharm, select the existing interpreter in `.venv` (Windows:
`.venv/Scripts/python.exe`; Linux/macOS: `.venv/bin/python`).
No model server, external database, GPU or API key is needed for foundation tests.
Configuration defaults and environment variable names are described in `.env.example`.
The configuration loader reads process environment variables, not `.env` files automatically.

## Design and progress

- [Architecture](docs/architecture.md)
- [Architectural decisions](docs/adr/README.md)
- [Development roadmap](https://github.com/AhmedShaef/agentic-incident-investigator/issues)
- [Project board](https://github.com/users/AhmedShaef/projects/15)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)

## License

[Apache-2.0](LICENSE).

# AutoBuilder

A local-first autonomous experimentation and software-building system.

AutoBuilder takes a high-level objective, explores multiple solution strategies, implements the most promising ones, evaluates them, and produces a structured report — all without requiring continuous human supervision.

## Architecture

AutoBuilder uses a **LangGraph StateGraph** with a supervisor (Orchestrator) coordinating 7 specialized agents:

1. **Research Agent** — searches for relevant approaches and libraries
2. **Architect Agent** — generates 3-5 labeled solution strategies (safe/fast/ambitious/weird)
3. **Branch Selector** — scores and selects top strategies for implementation
4. **Builder Agent** — scaffolds and implements code for each branch
5. **Evaluator Agent** — runs tests, linting, and LLM-as-judge scoring
6. **Critic Agent** — identifies failure modes and recommends continue/refine/terminate
7. **Memory Agent** — persists winning patterns and failures for future runs

Persistence uses two SQLite databases:
- `workspace/db/autobuilder.db` — domain data (runs, branches, evaluations, memory)
- `workspace/db/checkpoints.db` — LangGraph checkpoints (enables time-travel debugging)

## Quick Start

```bash
# Install
pip install -e ".[dev]"

# Copy and configure env
cp .env.example .env
# Edit .env and set ANTHROPIC_API_KEY

# Run unit tests (no API key needed)
pytest tests/unit/ -v

# Run integration tests
pytest tests/integration/ -v

# Submit a run
autobuilder run submit --objective "Build a CLI expense tracker in Python"

# Check status
autobuilder run list

# View run details
autobuilder run show <run_id>

# View final report
autobuilder run report <run_id>
```

## Configuration

Edit `autobuilder.toml` to tune:
- LLM model and temperature
- Branch budget (max branches, iterations, LLM calls)
- Research search provider and query count
- Evaluation weights and timeouts

Enable LangSmith tracing by setting `LANGCHAIN_API_KEY` in `.env` and `tracing.enabled = true` in `autobuilder.toml`.

## CLI Reference

```
autobuilder run submit --objective "..." [--constraints '{}'] [--async]
autobuilder run list [--status pending|running|completed|failed] [--limit 20]
autobuilder run show <run_id>
autobuilder run report <run_id>
autobuilder run cancel <run_id>
autobuilder memory list [--tag <tag>] [--limit 20]
autobuilder config
```

## Project Structure

```
autobuilder/
├── cli/            # Typer CLI commands
├── config/         # Pydantic Settings
├── db/             # SQLite repositories + migrations
├── graph/          # LangGraph StateGraph + routing
├── agents/         # All 7 agent implementations
├── tools/          # LangChain tool definitions
├── scoring/        # Branch scoring and pruning
├── evaluation/     # Test/lint/alignment metrics
├── memory/         # Memory store and retriever
└── reporting/      # Report generation (Jinja2)
```

## Phase Status

- **Phase 1 (current):** Full skeleton — persistence, CLI, graph wiring with stubbed agents
- **Phase 2 (next):** Real LLM agent logic, scoring formula, evaluation loop, report generation

## Extending

To add a new agent:
1. Create `autobuilder/agents/my_agent.py` inheriting `BaseAgent`
2. Implement `async def run(self, state: GraphState) -> dict`
3. Register in `graph/builder_graph.py`
4. Add routing in `graph/routers.py`

To add a new evaluation metric:
1. Create `autobuilder/evaluation/metrics/my_metric.py`
2. Add to `EvaluationRunner.run()` in `evaluation/runner.py`
3. Add weight in `EvaluationConfig.weights`

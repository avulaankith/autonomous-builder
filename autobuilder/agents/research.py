"""Research agent — web search + LLM summarization."""

from __future__ import annotations

import json
from typing import Any

import structlog

from .base import BaseAgent
from ..graph.state import GraphState
from ..utils.llm import get_fast_llm

log = structlog.get_logger()

_STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
    "being", "have", "has", "had", "do", "does", "did", "will", "would",
    "could", "should", "may", "might", "shall", "can", "build", "create",
    "make", "write", "implement", "simple", "basic", "that", "this", "it",
    "python", "using", "use", "which", "into", "as",
}


def _extract_domain_tags(objective: str, n: int = 3) -> list[str]:
    words = [w.lower().strip(".,!?") for w in objective.split()]
    return [w for w in words if w and w not in _STOP_WORDS][:n]


class ResearchAgent(BaseAgent):
    name = "research"

    async def run(self, state: GraphState) -> dict[str, Any]:
        objective = state.get("objective", "")
        log.info("research.start", objective=objective[:60])

        llm = get_fast_llm()
        llm_calls = 0

        # Try DuckDuckGo search first
        search_results: list[tuple[str, str]] = []
        queries = [
            f"{objective} python implementation approaches",
            f"{objective} libraries tools",
            f"{objective} best practices architecture",
        ]
        try:
            from langchain_community.tools import DuckDuckGoSearchRun
            ddg = DuckDuckGoSearchRun()
            for query in queries:
                try:
                    result = ddg.run(query)
                    if result and len(result) > 50:
                        search_results.append((query, result))
                except Exception as e:
                    log.debug("research.ddg_skip", query=query[:40], error=str(e)[:60])
        except Exception as e:
            log.warning("research.ddg_unavailable", error=str(e)[:80])

        findings: list[dict] = []

        if search_results:
            # Summarize each search result with LLM
            for query, raw in search_results:
                prompt = (
                    f'Extract a structured research finding from this search result for: "{query}"\n\n'
                    f"Search result:\n{raw[:3000]}\n\n"
                    f"Return a JSON object with keys:\n"
                    f"- source: main source/topic (string)\n"
                    f"- summary: 2-3 sentence summary of approaches found (string)\n"
                    f"- relevance_tags: 2-4 relevant tags (list of strings)\n"
                    f"- tradeoffs: key tradeoffs or considerations (string)\n\n"
                    f"Respond with ONLY valid JSON, no markdown."
                )
                try:
                    resp = await llm.ainvoke(prompt)
                    llm_calls += 1
                    text = resp.content.strip()
                    if text.startswith("```"):
                        text = "\n".join(text.splitlines()[1:])
                        text = text.rstrip("`").strip()
                    finding = json.loads(text)
                    finding.setdefault("source", query)
                    finding.setdefault("summary", "")
                    finding.setdefault("relevance_tags", _extract_domain_tags(objective))
                    finding.setdefault("tradeoffs", "")
                    findings.append(finding)
                except Exception as e:
                    log.warning("research.parse_error", error=str(e)[:80])
                    findings.append({
                        "source": query,
                        "summary": raw[:400],
                        "relevance_tags": _extract_domain_tags(objective),
                        "tradeoffs": "Could not parse structured output.",
                    })
                    llm_calls += 1
        else:
            # No web results — use LLM knowledge directly
            log.info("research.llm_only", reason="no web results")
            prompt = (
                f"You are a research assistant with broad software engineering knowledge.\n"
                f"Objective: {objective}\n\n"
                f"Generate 4 research findings covering:\n"
                f"1. Common implementation approaches\n"
                f"2. Useful Python libraries\n"
                f"3. Best practices and architecture patterns\n"
                f"4. Potential pitfalls to avoid\n\n"
                f"Return a JSON array of objects, each with keys: source, summary, relevance_tags, tradeoffs.\n"
                f"Respond with ONLY valid JSON array, no markdown."
            )
            try:
                resp = await llm.ainvoke(prompt)
                llm_calls += 1
                text = resp.content.strip()
                if text.startswith("```"):
                    text = "\n".join(text.splitlines()[1:])
                    text = text.rstrip("`").strip()
                parsed = json.loads(text)
                if isinstance(parsed, list):
                    findings = parsed
            except Exception as e:
                log.warning("research.llm_knowledge_error", error=str(e)[:80])
                findings = [{
                    "source": "llm_knowledge",
                    "summary": f"Standard Python approaches for: {objective}",
                    "relevance_tags": _extract_domain_tags(objective),
                    "tradeoffs": "Based on general knowledge without web search.",
                }]
                llm_calls += 1

        log.info("research.done", findings=len(findings), llm_calls=llm_calls)
        patch = self._increment_llm_calls(state, llm_calls)
        patch["research_findings"] = findings
        patch["current_phase"] = "research"
        return patch

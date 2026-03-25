"""Architect agent — generates solution strategies via LLM."""

from __future__ import annotations

import json
from typing import Any

import structlog

from .base import BaseAgent
from ..graph.state import GraphState
from ..utils.ids import new_ulid
from ..utils.llm import get_fast_llm

log = structlog.get_logger()

_SYSTEM_PROMPT = (
    "You are a software architect. Generate materially different solution strategies "
    "for the given objective. Each strategy must differ in fundamental approach, not just style."
)

_LABELS = ["safe", "fast", "ambitious", "weird", "hybrid"]


def _parse_strategies(raw: str) -> list[dict]:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].strip().startswith("```") else lines[1:])
        text = text.strip()

    parsed = json.loads(text)
    if not isinstance(parsed, list):
        raise ValueError("Expected JSON array")

    result = []
    for s in parsed:
        if not isinstance(s, dict):
            continue
        result.append({
            "id": s.get("id") or new_ulid(),
            "label": s.get("label") if s.get("label") in _LABELS else "safe",
            "title": str(s.get("title", "Untitled")),
            "summary": str(s.get("summary", "")),
            "assumptions": s.get("assumptions", []),
            "risks": s.get("risks", []),
            "eval_criteria": s.get("eval_criteria", ["correctness"]),
            "estimated_complexity": s.get("estimated_complexity", "medium"),
        })
    return result


class ArchitectAgent(BaseAgent):
    name = "architect"

    async def run(self, state: GraphState) -> dict[str, Any]:
        objective = state.get("objective", "")
        research_findings = state.get("research_findings", [])
        log.info("architect.start", objective=objective[:60])

        llm = get_fast_llm()

        research_summary = ""
        if research_findings:
            parts = []
            for f in research_findings[:5]:
                parts.append(f"- [{f.get('source', '?')}] {f.get('summary', '')[:200]}")
            research_summary = "\n".join(parts)

        user_prompt = (
            f"Objective: {objective}\n\n"
            f"Research findings:\n{research_summary or '(none)'}\n\n"
            f"Generate exactly 5 MATERIALLY DIFFERENT solution strategies as a JSON array.\n"
            f"CRITICAL: Each strategy must use a fundamentally different architecture, paradigm, or library stack.\n"
            f"Do NOT just vary the storage backend (SQLite vs Redis vs JSON) — that is too shallow.\n"
            f"Consider: different programming paradigms, libraries, user interfaces, data models, algorithms.\n\n"
            f"Each strategy object must have these exact keys:\n"
            f"- id: unique string (e.g. 'strat_1')\n"
            f"- label: one of [safe, fast, ambitious, weird, hybrid]\n"
            f"- title: short title naming the KEY library or approach used\n"
            f"- summary: 3-4 sentences — be SPECIFIC about which libraries, algorithms, patterns\n"
            f"- assumptions: list of 3-5 concrete assumptions\n"
            f"- risks: list of 3-5 concrete risks\n"
            f"- eval_criteria: list of 4-6 specific evaluation criteria for this strategy\n"
            f"- key_libraries: list of specific Python packages this strategy uses\n"
            f"- estimated_complexity: one of [very_low, low, medium, high, very_high]\n\n"
            f"Strategies must genuinely differ in approach, not just in minor configuration details.\n"
            f"Return ONLY valid JSON array, no markdown, no explanation."
        )

        total_calls = 0
        for attempt in range(3):
            try:
                resp = await llm.ainvoke([
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ])
                total_calls += 1
                strategies = _parse_strategies(resp.content)
                if strategies:
                    log.info("architect.done", count=len(strategies))
                    patch = self._increment_llm_calls(state, total_calls)
                    patch["strategies"] = strategies
                    patch["current_phase"] = "architecture"
                    return patch
            except json.JSONDecodeError as e:
                log.warning("architect.json_error", attempt=attempt, error=str(e)[:80])
                total_calls += 1
            except Exception as e:
                log.warning("architect.error", attempt=attempt, error=str(e)[:80])
                total_calls += 1

        # Final fallback: ask for simpler output
        log.warning("architect.fallback", note="asking for simplified JSON")
        try:
            simple_prompt = (
                f"List 3 different Python approaches to: {objective}\n"
                f'Return JSON array like: [{{"id":"s1","label":"safe","title":"...","summary":"...",'
                f'"assumptions":[],"risks":[],"eval_criteria":["correctness"],"estimated_complexity":"medium"}}]\n'
                f"Only JSON, no other text."
            )
            resp = await llm.ainvoke(simple_prompt)
            total_calls += 1
            strategies = _parse_strategies(resp.content)
            if strategies:
                patch = self._increment_llm_calls(state, total_calls)
                patch["strategies"] = strategies
                patch["current_phase"] = "architecture"
                return patch
        except Exception as e:
            log.error("architect.all_failed", error=str(e)[:80])

        # Hard fallback — generic strategies
        strategies = [
            {"id": new_ulid(), "label": "safe", "title": f"Standard approach: {objective[:40]}",
             "summary": "Use well-established Python libraries with comprehensive error handling.",
             "assumptions": ["Python stdlib available"], "risks": ["May be slower to implement"],
             "eval_criteria": ["correctness", "maintainability"], "estimated_complexity": "low"},
            {"id": new_ulid(), "label": "fast", "title": f"Minimal PoC: {objective[:40]}",
             "summary": "Fewest dependencies, core functionality only, iterate from there.",
             "assumptions": ["Speed over completeness"], "risks": ["Less robust"],
             "eval_criteria": ["speed", "simplicity"], "estimated_complexity": "very_low"},
        ]
        patch = self._increment_llm_calls(state, total_calls)
        patch["strategies"] = strategies
        patch["current_phase"] = "architecture"
        return patch

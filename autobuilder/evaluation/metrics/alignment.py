"""Alignment metric: LLM-as-judge."""

from __future__ import annotations


async def alignment_score(
    objective: str,
    code_summary: str,
    model: str | None = None,
) -> float:
    """Use LLM to judge if the implementation satisfies the objective.

    Falls back to keyword heuristic if no LLM credentials are available.
    """
    from ...utils.llm import has_llm_credentials, get_fast_llm

    if not has_llm_credentials():
        return _keyword_heuristic(objective, code_summary)

    try:
        llm = get_fast_llm()
        prompt = (
            f"Rate from 0.0 to 1.0 how well this implementation satisfies the objective.\n\n"
            f"Objective: {objective}\n"
            f"Implementation summary: {code_summary}\n\n"
            f"Respond with ONLY a decimal number between 0.0 and 1.0. Nothing else."
        )
        response = await llm.ainvoke(prompt)
        try:
            return float(response.content.strip())
        except (ValueError, AttributeError):
            return 0.5
    except Exception:
        return _keyword_heuristic(objective, code_summary)


def _keyword_heuristic(objective: str, output_summary: str) -> float:
    """Fallback: simple keyword overlap heuristic."""
    obj_words = set(objective.lower().split())
    out_words = set(output_summary.lower().split())
    if not obj_words:
        return 0.5
    overlap = len(obj_words & out_words) / len(obj_words)
    return round(min(1.0, overlap * 2), 2)


# Keep old stub name for backward compatibility
async def alignment_score_stub(objective: str, output_summary: str) -> float:
    return await alignment_score(objective, output_summary)

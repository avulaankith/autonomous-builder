"""Builder agent — generates real, working code via per-file LLM calls."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

import structlog

from .base import BaseAgent
from ..graph.state import GraphState
from ..utils.llm import get_llm

log = structlog.get_logger()


def _classify_kind(filename: str) -> str:
    fn = filename.lower()
    if fn.startswith("test_") or fn.endswith("_test.py"):
        return "test"
    if fn.endswith(".py"):
        return "code"
    if fn == "requirements.txt":
        return "requirements"
    if fn.endswith(".md"):
        return "docs"
    return "other"


def _extract_code_block(text: str, lang: str = "") -> str:
    """Extract content from a markdown code block, or return text as-is."""
    pattern = rf"```{lang}\s*\n(.*?)```" if lang else r"```[\w]*\n(.*?)```"
    m = re.search(pattern, text, re.DOTALL)
    if m:
        return m.group(1).strip()
    m = re.search(r"`([^`]+)`", text, re.DOTALL)
    if m and len(m.group(1)) > 20:
        return m.group(1).strip()
    return text.strip()


def _build_feature_checklist(objective: str, strategy: dict) -> str:
    """Build an explicit feature checklist from objective + strategy."""
    lines = [f"Objective: {objective}"]

    # Pull key_libraries if architect provided them
    libs = strategy.get("key_libraries", [])
    if libs:
        lines.append(f"Required libraries: {', '.join(libs)}")

    # Pull assumptions as explicit requirements
    assumptions = strategy.get("assumptions", [])
    if assumptions:
        lines.append("Assumptions to satisfy:")
        for a in assumptions[:5]:
            lines.append(f"  - {a}")

    # Derive feature checklist from objective text
    obj_lower = objective.lower()
    features = []

    feature_map = [
        (["cli", "command", "argument", "arg"], "CLI interface with subcommands/arguments"),
        (["database", "sqlite", "db", "store", "persist", "storage"], "Persistent storage (database/file)"),
        (["encrypt", "decrypt", "crypto", "fernet", "aes", "secure"], "Encryption/security"),
        (["password", "passwd", "credential"], "Password/credential handling"),
        (["generate", "generator"], "Generation functionality"),
        (["search", "find", "lookup", "query", "retrieve"], "Search/retrieval functionality"),
        (["list", "display", "show", "view"], "List/display functionality"),
        (["add", "insert", "create", "new"], "Add/create functionality"),
        (["delete", "remove", "drop"], "Delete/remove functionality"),
        (["edit", "update", "modify", "change"], "Edit/update functionality"),
        (["neural", "network", "nn", "model", "train", "learn"], "ML model training and inference"),
        (["web", "http", "api", "rest", "flask", "fastapi"], "Web/API interface"),
        (["scrape", "crawl", "extract", "parse"], "Web scraping/parsing"),
        (["csv", "excel", "spreadsheet"], "CSV/spreadsheet support"),
        (["json", "yaml", "toml", "config"], "Configuration/serialization"),
        (["async", "concurrent", "parallel"], "Async/concurrent processing"),
        (["image", "video", "vision", "cv", "detect"], "Computer vision/media processing"),
        (["vlm", "vision language", "clip", "llava"], "Vision Language Model integration"),
        (["test", "unit test", "pytest"], "Test suite"),
        (["report", "output", "export", "print"], "Output/reporting"),
        (["import", "load", "read"], "Import/load functionality"),
    ]

    for keywords, description in feature_map:
        if any(kw in obj_lower for kw in keywords):
            features.append(description)

    if features:
        lines.append("Required features (implement ALL of these):")
        for i, f in enumerate(features, 1):
            lines.append(f"  [{i}] {f}")

    return "\n".join(lines)


class BuilderAgent(BaseAgent):
    name = "builder"

    async def run(self, state: GraphState) -> dict[str, Any]:
        active_id = state.get("active_branch_id")
        if not active_id:
            return {"current_phase": "selection"}

        branches = dict(state.get("branches", {}))
        if active_id not in branches:
            return {"current_phase": "building"}

        branch = dict(branches[active_id])
        objective = state.get("objective", "")
        run_id = state.get("run_id", "unknown")
        user_id = state.get("user_id", "")
        # is_refinement: branch has been built before (iteration > 0) and critic said refine
        iteration = branch.get("iteration", 0)
        is_refinement = iteration > 0 and branch.get("recommendation") == "refine"

        log.info("builder.start", branch_id=active_id, label=branch.get("label"),
                 iteration=iteration, is_refinement=is_refinement)

        from ..config.loader import load_settings
        settings = load_settings()
        branch_dir = Path(settings.runs_dir) / run_id / active_id
        branch_dir.mkdir(parents=True, exist_ok=True)

        # Load memory context for this domain
        memory_context = await self._load_memory_context(objective, user_id, settings.db_path)

        # Build critique context for refinement pass
        critique_context = ""
        if is_refinement:
            critique = branch.get("critique", [])
            eval_results = branch.get("eval_results", {})
            if critique:
                critique_context = (
                    "\n\nPREVIOUS ATTEMPT FAILED — fix ALL of these issues:\n"
                    + "\n".join(f"  - {c}" for c in critique)
                    + f"\n\nPrevious evaluation scores: {eval_results}\n"
                    + "Do NOT repeat the same mistakes.\n"
                )

        files, llm_calls = await self._generate_code(
            objective, branch, branch_dir, critique_context, memory_context
        )

        artifacts = []
        for filename, content in files.items():
            file_path = branch_dir / filename
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content, encoding="utf-8")
            content_hash = hashlib.sha256(content.encode()).hexdigest()[:16]
            artifacts.append({
                "path": str(file_path),
                "kind": _classify_kind(filename),
                "content_hash": content_hash,
                "filename": filename,
            })
            log.debug("builder.wrote", file=filename, chars=len(content))

        await self._record_artifacts(active_id, run_id, artifacts, settings.db_path)
        await self._update_branch_building_in_db(active_id, settings.db_path)

        branch["status"] = "built"
        branch["artifacts"] = artifacts
        branch["iteration"] = iteration + 1  # always increment so router tracks it
        branches[active_id] = branch

        patch = self._increment_llm_calls(state, llm_calls)
        patch["branches"] = branches
        patch["current_phase"] = "building"  # always "building" — router handles evaluator routing
        return patch

    async def _load_memory_context(
        self, objective: str, user_id: str, db_path: str
    ) -> str:
        """Load relevant past lessons and failures from memory."""
        if not user_id:
            return ""
        try:
            from ..memory.retriever import MemoryRetriever
            from ..agents.research import _extract_domain_tags
            domain_tags = _extract_domain_tags(objective, n=3)
            retriever = MemoryRetriever(db_path=db_path, user_id=user_id)

            failures = await retriever.get_failures(domain_tags)
            wins = await retriever.get_winning_patterns(domain_tags)

            parts = []
            if wins:
                parts.append("Past successful approaches (reference):")
                for w in wins[:2]:
                    c = w.content if isinstance(w.content, dict) else {}
                    parts.append(f"  - {c.get('label', '?')}: {c.get('strategy_summary', '')[:120]}")

            if failures:
                parts.append("Known failure patterns to AVOID:")
                for f in failures[:3]:
                    c = f.content if isinstance(f.content, dict) else {}
                    modes = c.get("failure_modes", [])
                    if modes:
                        parts.append(f"  - {c.get('label', '?')}: {'; '.join(str(m) for m in modes[:2])}")

            return "\n".join(parts) if parts else ""
        except Exception as e:
            log.debug("builder.memory_skip", error=str(e)[:60])
            return ""

    async def _generate_code(
        self, objective: str, branch: dict, branch_dir: Path,
        critique_context: str = "", memory_context: str = ""
    ) -> tuple[dict[str, str], int]:
        """Generate each file with a separate LLM call."""
        llm = get_llm()
        strategy = branch.get("strategy_details", {})
        label = branch.get("label", "safe")

        feature_checklist = _build_feature_checklist(objective, strategy)

        context = (
            f"Strategy ({label}): {strategy.get('title', 'Standard implementation')}\n"
            f"Approach: {strategy.get('summary', '')}\n"
        )

        if memory_context:
            context += f"\nMemory context:\n{memory_context}\n"

        files: dict[str, str] = {}
        llm_calls = 0

        import asyncio
        from ..config.loader import load_settings as _ls
        _pace = 0.5 if _ls().llm.provider == "groq" else 0  # pace groq calls

        # --- Generate main.py ---
        main_prompt = (
            f"{feature_checklist}\n\n"
            f"{context}\n"
            f"{critique_context}\n"
            f"Write a complete, FULLY WORKING main.py Python file.\n"
            f"RULES:\n"
            f"  1. Implement EVERY feature in the checklist — no stubs, no TODO comments\n"
            f"  2. Write real working logic, not placeholder code\n"
            f"  3. Use the specific libraries listed in 'Required libraries' if provided\n"
            f"  4. CLI: use argparse or click with proper subcommands\n"
            f"  5. Database: create tables and do real SQL queries\n"
            f"  6. ML: actually train/load the model, not just define it\n"
            f"  7. Has a main() function and if __name__ == '__main__': main()\n"
            f"  8. Handle errors gracefully with meaningful messages\n\n"
            f"Return ONLY Python code. No explanation. No markdown fences."
        )
        try:
            resp = await llm.ainvoke(main_prompt)
            llm_calls += 1
            main_code = _extract_code_block(resp.content, "python")

            if len(main_code) > 100:
                # Self-verify: if code looks too short for the objective complexity, expand
                if len(main_code) < 1500 and len(feature_checklist) > 200:
                    verify_prompt = (
                        f"Review this implementation for the objective: {objective}\n\n"
                        f"Current code:\n```python\n{main_code}\n```\n\n"
                        f"Required features:\n{feature_checklist}\n\n"
                        f"Is anything missing or incomplete? If yes, rewrite the COMPLETE "
                        f"implementation with ALL features. If it's complete, return it as-is.\n"
                        f"Return ONLY Python code. No explanation. No markdown fences."
                    )
                    resp2 = await llm.ainvoke(verify_prompt)
                    llm_calls += 1
                    verified = _extract_code_block(resp2.content, "python")
                    if len(verified) > len(main_code):
                        main_code = verified
                        log.info("builder.expanded", chars=len(main_code))

                files["main.py"] = main_code
            else:
                raise ValueError("Too short")
        except Exception as e:
            log.warning("builder.main_error", error=str(e)[:80])
            files["main.py"] = (
                f'"""Implementation: {objective}"""\n\n\n'
                f"def main():\n    pass\n\n\nif __name__ == '__main__':\n    main()\n"
            )
            llm_calls += 1

        if _pace: await asyncio.sleep(_pace)
        # --- Generate tests ---
        test_prompt = (
            f"Objective: {objective}\n"
            f"Strategy: {strategy.get('title', '')}\n\n"
            f"Here is the implementation (main.py):\n\n```python\n{files.get('main.py', '')[:3000]}\n```\n\n"
            f"Write test_main.py with pytest tests that test the ACTUAL behavior.\n"
            f"Requirements:\n"
            f"  - At least 4 meaningful tests covering different features\n"
            f"  - Import specific functions: from main import <function_name>\n"
            f"  - Do NOT import framework classes (e.g. 'from main import Sequential' is WRONG)\n"
            f"  - Test happy paths AND edge cases AND error handling\n"
            f"  - For file/DB side effects: use monkeypatch.chdir(tmp_path) to isolate tests\n"
            f"  - If using click CLI: use CliRunner().invoke(cli_func, args) and check exit_code and output\n"
            f"  - NEVER use CliRunner.isolated_filesystem(temp_path=...) — it is NOT supported\n"
            f"  - Instead of isolated_filesystem, use monkeypatch.chdir(tmp_path) before invoking CLI\n"
            f"  - Tests must be self-contained, deterministic, and import-safe\n\n"
            f"Return ONLY Python test code. No explanation. No markdown fences."
        )
        try:
            resp = await llm.ainvoke(test_prompt)
            llm_calls += 1
            test_code = _extract_code_block(resp.content, "python")
            if len(test_code) > 30:
                files["test_main.py"] = test_code
            else:
                raise ValueError("Too short")
        except Exception as e:
            log.warning("builder.test_error", error=str(e)[:80])
            files["test_main.py"] = (
                "from main import main\n\n\ndef test_main_runs():\n    main()\n"
            )
            llm_calls += 1

        if _pace: await asyncio.sleep(_pace)
        # --- Generate requirements.txt ---
        req_prompt = (
            f"For this Python project:\nObjective: {objective}\n"
            f"Strategy libraries: {strategy.get('key_libraries', [])}\n"
            f"main.py uses:\n```\n{files.get('main.py', '')[:1500]}\n```\n\n"
            f"List ONLY the external pip package names needed (one per line).\n"
            f"stdlib modules (os, sys, json, sqlite3, hashlib, etc.) do NOT belong here.\n"
            f"If only stdlib is used, return empty.\n"
            f"No version pins. No comments. Only package names. One per line."
        )
        try:
            resp = await llm.ainvoke(req_prompt)
            llm_calls += 1
            req_text = resp.content.strip()
            lines = [
                l.strip() for l in req_text.splitlines()
                if l.strip()
                and not l.strip().startswith("#")
                and not l.strip().startswith("```")
                and " " not in l.strip()
                and len(l.strip()) < 50
                and l.strip().replace("-", "").replace("_", "").replace(".", "").isalnum()
            ]
            files["requirements.txt"] = "\n".join(lines) + "\n" if lines else ""
        except Exception as e:
            log.warning("builder.req_error", error=str(e)[:80])
            files["requirements.txt"] = ""
            llm_calls += 1

        if _pace: await asyncio.sleep(_pace)
        # --- Generate README ---
        readme_prompt = (
            f"Write a concise README.md for:\nObjective: {objective}\n"
            f"Strategy: {strategy.get('title', '')}\n"
            f"Approach: {strategy.get('summary', '')}\n\n"
            f"Include: what it does, setup (pip install -r requirements.txt), "
            f"usage examples with real commands, how to run tests (pytest).\n"
            f"Keep it practical and specific. Return markdown directly."
        )
        try:
            resp = await llm.ainvoke(readme_prompt)
            llm_calls += 1
            files["README.md"] = resp.content.strip()
        except Exception as e:
            log.warning("builder.readme_error", error=str(e)[:80])
            files["README.md"] = f"# {objective}\n\n## Usage\n\n```bash\npython main.py\n```\n"
            llm_calls += 1

        log.info("builder.generated", files=list(files.keys()), llm_calls=llm_calls,
                 main_size=len(files.get("main.py", "")))
        return files, llm_calls

    async def _update_branch_building_in_db(self, branch_id: str, db_path: str) -> None:
        try:
            from ..db.connection import get_db
            from ..db.repositories.branches import BranchRepository
            async with get_db(db_path) as db:
                repo = BranchRepository(db)
                await repo.update_status(branch_id, "building")
        except Exception as e:
            log.warning("builder.db_sync_error", error=str(e)[:80])

    async def _record_artifacts(
        self, branch_id: str, run_id: str, artifacts: list[dict], db_path: str,
    ) -> None:
        try:
            from ..db.connection import get_db
            from ..db.repositories.artifacts import ArtifactRepository
            async with get_db(db_path) as db:
                repo = ArtifactRepository(db)
                for art in artifacts:
                    await repo.create(
                        branch_id=branch_id, run_id=run_id,
                        kind=art["kind"], path=art["path"],
                        content_hash=art.get("content_hash"),
                    )
        except Exception as e:
            log.warning("builder.artifact_db_error", error=str(e)[:80])

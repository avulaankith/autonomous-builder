"""LangGraph StateGraph construction for AutoBuilder."""

from __future__ import annotations

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from .state import GraphState
from .routers import route_from_orchestrator
from ..agents.orchestrator import OrchestratorAgent
from ..agents.research import ResearchAgent
from ..agents.architect import ArchitectAgent
from ..agents.branch_selector import BranchSelectorAgent
from ..agents.builder import BuilderAgent
from ..agents.evaluator import EvaluatorAgent
from ..agents.critic import CriticAgent
from ..agents.memory_agent import MemoryAgent
from ..agents.report_generator import ReportGeneratorAgent
from ..config.settings import Settings


def _make_node(agent_instance):
    """Wrap an agent's run() method as a LangGraph node function."""
    async def node_fn(state: GraphState) -> dict:
        return await agent_instance.run(state)
    node_fn.__name__ = agent_instance.name
    return node_fn


def build_graph(settings: Settings, checkpointer=None):
    """Build and compile the AutoBuilder StateGraph."""
    workflow = StateGraph(GraphState)

    # Instantiate agents
    orchestrator = OrchestratorAgent()
    research = ResearchAgent()
    architect = ArchitectAgent()
    branch_selector = BranchSelectorAgent()
    builder = BuilderAgent()
    evaluator = EvaluatorAgent()
    critic = CriticAgent()
    memory = MemoryAgent()
    report_generator = ReportGeneratorAgent()

    # Add nodes
    workflow.add_node("orchestrator", _make_node(orchestrator))
    workflow.add_node("research", _make_node(research))
    workflow.add_node("architect", _make_node(architect))
    workflow.add_node("branch_selector", _make_node(branch_selector))
    workflow.add_node("builder", _make_node(builder))
    workflow.add_node("evaluator", _make_node(evaluator))
    workflow.add_node("critic", _make_node(critic))
    workflow.add_node("memory", _make_node(memory))
    workflow.add_node("report_generator", _make_node(report_generator))

    # Entry point
    workflow.set_entry_point("orchestrator")

    # Orchestrator routes to all other nodes
    workflow.add_conditional_edges(
        "orchestrator",
        route_from_orchestrator,
        {
            "research": "research",
            "architect": "architect",
            "branch_selector": "branch_selector",
            "builder": "builder",
            "evaluator": "evaluator",
            "critic": "critic",
            "memory": "memory",
            "report_generator": "report_generator",
            END: END,
        },
    )

    # All workers return to orchestrator
    for node in ["research", "architect", "branch_selector", "builder",
                 "evaluator", "critic", "memory", "report_generator"]:
        workflow.add_edge(node, "orchestrator")

    return workflow.compile(checkpointer=checkpointer)

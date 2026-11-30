"""Ponto de extensão para o fluxo LangGraph. Mantém funcionamento sem credenciais."""
from typing import TypedDict

class AnalysisState(TypedDict, total=False):
    question: str
    schema: dict
    plan: dict
    result: dict

def build_graph():
    """Cria grafo de etapas quando LangGraph está instalado.

    O MVP usa o fluxo determinístico de main.py. Este grafo explicita as
    etapas para uma futura integração com modelos, sem executar SQL gerado
    livremente por um LLM.
    """
    try:
        from langgraph.graph import StateGraph, END
    except ImportError as exc:
        raise RuntimeError("Instale os requisitos do backend para habilitar o grafo") from exc
    def plan(state: AnalysisState):
        return {"plan": {"question": state.get("question", ""), "schema_received": bool(state.get("schema"))}}
    graph=StateGraph(AnalysisState)
    graph.add_node("planejar",plan)
    graph.set_entry_point("planejar")
    graph.add_edge("planejar",END)
    return graph.compile()

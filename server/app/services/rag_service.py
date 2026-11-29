"""
RAG Service — Retrieval-Augmented Generation Engine.
Uses PostgreSQL full-text search (vector_store.py), no LangChain dependency.
Integrates with LLMService (Gemini) for response generation.
"""
import logging
from app.services.vector_store import query_regulations
from app.services.llm_service import LLMService

logger = logging.getLogger(__name__)


def generate_rag_response(query: str) -> dict:
    """
    Full RAG pipeline: retrieve context → generate response.
    Returns dict with {answer, context_used, source}.
    """
    # 1. Retrieve relevant context from PostgreSQL Full-Text Search
    context = query_regulations(query)

    # 2. Generate response via LLMService (Gemini → rule-based)
    ai_res = LLMService.generate_response(query, context)
    answer = ai_res.get("answer", "") if isinstance(ai_res, dict) else str(ai_res)

    return {
        "answer": answer,
        "context_used": [context] if context else [],
        "source": "rag_pipeline"
    }

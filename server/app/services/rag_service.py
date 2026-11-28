"""
RAG Service — Retrieval-Augmented Generation Engine.
Uses ChromaDB native API for vector search (no LangChain dependency).
Integrates with CendolNLP for response generation.
"""
import logging
from app.services.vector_store import query_regulations
from app.services.cendol_service import CendolNLPService

logger = logging.getLogger(__name__)


def generate_rag_response(query: str) -> dict:
    """
    Full RAG pipeline: retrieve context → generate response.
    Returns dict with {answer, context_used, source}.
    """
    # 1. Retrieve relevant context from PostgreSQL Full-Text Search
    context = query_regulations(query)

    # 2. Generate response via CendolNLP (with auto-fallback)
    ai_res = CendolNLPService.generate_response(query, context)
    answer = ai_res.get("answer", "") if isinstance(ai_res, dict) else str(ai_res)

    return {
        "answer": answer,
        "context_used": [context] if context else [],
        "source": "rag_pipeline"
    }

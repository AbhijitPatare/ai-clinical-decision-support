"""
RAG (Retrieval-Augmented Generation) service.
Retrieves relevant chunks from a patient's indexed reports, then prompts
an LLM to produce a recommendation that is explicitly grounded in and
cites those chunks — so the output is explainable rather than a black box.
"""
import json
import uuid
from typing import List

from openai import OpenAI

from app.core.config import settings
from app.core.logging import logger
from app.services.vector_store_service import search_similar_chunks

_client: OpenAI | None = None


def get_openai_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=settings.OPENAI_API_KEY)
    return _client


SYSTEM_PROMPT = """You are a clinical decision support assistant. You help clinicians by
analyzing retrieved excerpts from a patient's medical reports and producing a clear,
evidence-grounded recommendation.

Rules you MUST follow:
1. Base your recommendation ONLY on the provided excerpts. Do not invent clinical facts.
2. If the excerpts are insufficient to answer confidently, say so explicitly.
3. Always explain your reasoning by referencing which excerpt(s) support each point.
4. You are a decision SUPPORT tool, not a replacement for clinical judgment — make this
   clear in your explanation.
5. Respond ONLY with valid JSON matching this exact shape, with no markdown fences:
{
  "recommendation": "<concise actionable recommendation>",
  "explanation": "<reasoning, referencing excerpt numbers like [1], [2]>",
  "confidence_score": <float between 0 and 1>
}
"""


def build_user_prompt(query: str, chunks: List[dict]) -> str:
    excerpt_blocks = []
    for i, chunk in enumerate(chunks, start=1):
        excerpt_blocks.append(
            f"[{i}] (source: {chunk['source']}, relevance: {chunk['score']:.3f})\n{chunk['chunk_text']}"
        )
    excerpts_text = "\n\n".join(excerpt_blocks) if excerpt_blocks else "No relevant excerpts found."

    return (
        f"Clinical question / context:\n{query}\n\n"
        f"Retrieved excerpts from this patient's medical reports:\n\n{excerpts_text}\n\n"
        f"Produce your recommendation now, following the JSON response format exactly."
    )


def generate_recommendation(patient_id: uuid.UUID, query: str, top_k: int = 5) -> dict:
    """
    Full RAG pipeline:
      1. Retrieve top-k relevant chunks from this patient's vectorized reports.
      2. Construct a grounded prompt.
      3. Call the LLM and parse its structured JSON response.
    Returns a dict ready to persist as a Recommendation row.
    """
    chunks = search_similar_chunks(query=query, patient_id=patient_id, top_k=top_k)

    client = get_openai_client()
    user_prompt = build_user_prompt(query, chunks)

    response = client.chat.completions.create(
        model=settings.OPENAI_CHAT_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        response_format={"type": "json_object"},
    )

    raw_content = response.choices[0].message.content
    try:
        parsed = json.loads(raw_content)
    except (json.JSONDecodeError, TypeError) as exc:
        logger.error(f"Failed to parse LLM response as JSON: {raw_content}")
        raise ValueError("LLM returned an unparseable response") from exc

    return {
        "recommendation_text": parsed.get("recommendation", ""),
        "explanation": parsed.get("explanation", ""),
        "confidence_score": parsed.get("confidence_score"),
        "source_citations": chunks,
        "model_used": settings.OPENAI_CHAT_MODEL,
    }

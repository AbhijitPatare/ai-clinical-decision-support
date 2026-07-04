"""
Vector store service. Wraps Qdrant for storing and retrieving
embedded chunks of clinical report text. Uses OpenAI embeddings
via LangChain's text splitter + embeddings client.
"""
import uuid
from typing import List

from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointIdsList,
    PointStruct,
    VectorParams,
)

from app.core.config import settings
from app.core.logging import logger

EMBEDDING_DIM = 1536  # text-embedding-3-small output dimension

_client: QdrantClient | None = None
_embeddings: OpenAIEmbeddings | None = None


def get_qdrant_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
    return _client


def get_embeddings_client() -> OpenAIEmbeddings:
    global _embeddings
    if _embeddings is None:
        _embeddings = OpenAIEmbeddings(
            model=settings.OPENAI_EMBEDDING_MODEL,
            api_key=settings.OPENAI_API_KEY,
        )
    return _embeddings


def ensure_collection_exists() -> None:
    client = get_qdrant_client()
    collections = [c.name for c in client.get_collections().collections]
    if settings.QDRANT_COLLECTION_NAME not in collections:
        logger.info(f"Creating Qdrant collection: {settings.QDRANT_COLLECTION_NAME}")
        client.create_collection(
            collection_name=settings.QDRANT_COLLECTION_NAME,
            vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
        )
        # Index patient_id since every retrieval query filters on it —
        # this lets Qdrant use the payload index instead of a full scan.
        client.create_payload_index(
            collection_name=settings.QDRANT_COLLECTION_NAME,
            field_name="patient_id",
            field_schema="keyword",
        )


def chunk_text(text: str, chunk_size: int = 800, chunk_overlap: int = 100) -> List[str]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    return splitter.split_text(text)


def index_report_text(
    report_id: uuid.UUID,
    patient_id: uuid.UUID,
    text: str,
    source_filename: str,
) -> List[str]:
    """
    Chunks report text, embeds each chunk, and upserts into Qdrant.
    Returns the list of generated point IDs so they can be tracked
    against the report row (for later deletion/auditing).
    """
    ensure_collection_exists()
    client = get_qdrant_client()
    embeddings = get_embeddings_client()

    chunks = chunk_text(text)
    if not chunks:
        return []

    vectors = embeddings.embed_documents(chunks)

    point_ids: List[str] = []
    points: List[PointStruct] = []
    for chunk, vector in zip(chunks, vectors):
        point_id = str(uuid.uuid4())
        point_ids.append(point_id)
        points.append(
            PointStruct(
                id=point_id,
                vector=vector,
                payload={
                    "report_id": str(report_id),
                    "patient_id": str(patient_id),
                    "source": source_filename,
                    "chunk_text": chunk,
                },
            )
        )

    client.upsert(collection_name=settings.QDRANT_COLLECTION_NAME, points=points)
    logger.info(f"Indexed {len(points)} chunks for report {report_id}")
    return point_ids


def search_similar_chunks(query: str, patient_id: uuid.UUID, top_k: int = 5) -> List[dict]:
    """
    Embeds the query and retrieves the most relevant chunks for this
    patient, so recommendations are grounded in that patient's own
    clinical documents rather than the whole corpus.
    """
    ensure_collection_exists()
    client = get_qdrant_client()
    embeddings = get_embeddings_client()

    query_vector = embeddings.embed_query(query)

    results = client.query_points(
        collection_name=settings.QDRANT_COLLECTION_NAME,
        query=query_vector,
        limit=top_k,
        query_filter=Filter(
            must=[FieldCondition(key="patient_id", match=MatchValue(value=str(patient_id)))]
        ),
    ).points

    return [
        {
            "chunk_text": point.payload.get("chunk_text", ""),
            "source": point.payload.get("source", "unknown"),
            "score": point.score,
        }
        for point in results
    ]


def delete_report_vectors(point_ids: List[str]) -> None:
    if not point_ids:
        return
    client = get_qdrant_client()
    client.delete(
        collection_name=settings.QDRANT_COLLECTION_NAME,
        points_selector=PointIdsList(points=point_ids),
    )

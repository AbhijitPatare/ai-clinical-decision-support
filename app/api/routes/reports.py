import shutil
import uuid
from pathlib import Path
from typing import List

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, require_permission
from app.core.config import settings
from app.core.logging import logger
from app.db.session import get_db
from app.models.patient import Patient
from app.models.recommendation import Recommendation
from app.models.report import MedicalReport, ReportStatus
from app.models.user import User
from app.schemas.recommendation import RecommendationOut
from app.schemas.report import RecommendationRequest, ReportDetailOut, ReportOut
from app.services.audit_service import record_audit_event
from app.services.ocr_service import extract_text
from app.services.rag_service import generate_recommendation
from app.services.vector_store_service import index_report_text

router = APIRouter(prefix="/reports", tags=["Medical Reports"])

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".bmp"}
MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB


async def _process_report_background(report_id: uuid.UUID, file_path: str, db_factory):
    """
    Runs OCR + vector indexing outside the request/response cycle so the
    upload endpoint returns immediately. Uses its own DB session since
    background tasks outlive the original request's session.
    """
    async with db_factory() as db:
        report = await db.get(MedicalReport, report_id)
        if report is None:
            return
        try:
            report.status = ReportStatus.OCR_IN_PROGRESS
            await db.commit()

            extracted_text = extract_text(file_path)
            report.extracted_text = extracted_text
            report.status = ReportStatus.OCR_COMPLETE
            await db.commit()

            point_ids = index_report_text(
                report_id=report.id,
                patient_id=report.patient_id,
                text=extracted_text,
                source_filename=report.original_filename,
            )
            report.vector_ids = ",".join(point_ids)
            report.status = ReportStatus.INDEXED
            await db.commit()

        except Exception as exc:
            logger.error(f"Failed processing report {report_id}: {exc}")
            report.status = ReportStatus.FAILED
            await db.commit()


@router.post("/upload", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
async def upload_report(
    patient_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    request: Request,
    file: UploadFile = File(...),
    report_type: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("report:create")),
):
    patient = await db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File exceeds 25MB limit")

    stored_filename = f"{uuid.uuid4()}{ext}"
    storage_path = UPLOAD_DIR / stored_filename
    with open(storage_path, "wb") as f:
        f.write(contents)

    report = MedicalReport(
        patient_id=patient_id,
        uploaded_by_id=current_user.id,
        original_filename=file.filename,
        storage_path=str(storage_path),
        report_type=report_type,
        status=ReportStatus.UPLOADED,
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)

    await record_audit_event(
        db,
        user_id=current_user.id,
        action="report:create",
        resource_type="MedicalReport",
        resource_id=str(report.id),
        ip_address=get_client_ip(request),
        details=f"filename={file.filename}",
    )

    # Import locally to avoid circular import at module load time
    from app.db.session import AsyncSessionLocal

    background_tasks.add_task(_process_report_background, report.id, str(storage_path), AsyncSessionLocal)

    return report


@router.get("/patient/{patient_id}", response_model=List[ReportOut])
async def list_reports_for_patient(
    patient_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("report:read")),
):
    result = await db.execute(select(MedicalReport).where(MedicalReport.patient_id == patient_id))
    return result.scalars().all()


@router.get("/{report_id}", response_model=ReportDetailOut)
async def get_report(
    report_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("report:read")),
):
    report = await db.get(MedicalReport, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return report


@router.post("/{report_id}/recommend", response_model=RecommendationOut)
async def get_recommendation(
    report_id: uuid.UUID,
    payload: RecommendationRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("recommendation:create")),
):
    """
    Core RAG endpoint: given a clinical question about a patient, retrieves
    relevant chunks from their indexed reports and asks the LLM to produce
    an explainable, citation-backed recommendation.
    """
    report = await db.get(MedicalReport, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    if report.status != ReportStatus.INDEXED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Report is not yet indexed (status={report.status.value}). Try again shortly.",
        )

    try:
        result = generate_recommendation(
            patient_id=report.patient_id,
            query=payload.query,
            top_k=payload.top_k,
        )
    except Exception as exc:
        logger.error(f"RAG generation failed for report {report_id}: {exc}")
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Recommendation generation failed")

    import json

    recommendation = Recommendation(
        report_id=report_id,
        query=payload.query,
        recommendation_text=result["recommendation_text"],
        explanation=result["explanation"],
        source_citations=json.dumps(result["source_citations"]),
        confidence_score=result["confidence_score"],
        model_used=result["model_used"],
    )
    db.add(recommendation)
    await db.commit()
    await db.refresh(recommendation)

    await record_audit_event(
        db,
        user_id=current_user.id,
        action="recommendation:create",
        resource_type="Recommendation",
        resource_id=str(recommendation.id),
        ip_address=get_client_ip(request),
        details=f"query={payload.query[:200]}",
    )

    # Build response with parsed citations
    response = RecommendationOut.model_validate(recommendation)
    response.source_citations = result["source_citations"]
    return response

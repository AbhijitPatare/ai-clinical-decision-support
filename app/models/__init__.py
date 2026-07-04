"""
Importing all models here ensures they are registered against Base.metadata
so Alembic autogenerate and Base.metadata.create_all() can discover them.
"""
from app.models.user import User  # noqa: F401
from app.models.patient import Patient  # noqa: F401
from app.models.report import MedicalReport, ReportStatus  # noqa: F401
from app.models.recommendation import Recommendation  # noqa: F401
from app.models.audit_log import AuditLog  # noqa: F401

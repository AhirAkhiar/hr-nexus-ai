from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database.connection import get_db
from backend.database.models import User
from backend.database.schemas import AnalyticsOverview
from backend.services import analytics_service
from backend.services.auth_service import get_current_active_user

router = APIRouter(prefix="/api/analytics", tags=["HR Analytics"])


@router.get("/overview", response_model=AnalyticsOverview)
def analytics_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> AnalyticsOverview:
    """Return role-scoped HR analytics metrics and breakdown series."""
    return analytics_service.get_analytics_overview(db, current_user)

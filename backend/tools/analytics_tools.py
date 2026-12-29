from sqlalchemy.orm import Session

from backend.database.models import User
from backend.database.schemas import AnalyticsOverview
from backend.services import analytics_service


def get_hr_analytics_overview(db: Session, current_user: User) -> AnalyticsOverview:
    """Retrieve role-scoped HR analytics overview."""
    return analytics_service.get_analytics_overview(db, current_user)

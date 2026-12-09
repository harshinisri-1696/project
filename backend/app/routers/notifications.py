from fastapi import APIRouter, Depends
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import Notification, User
from app.schemas import NotificationOut

router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications"])


@router.get("", response_model=list[NotificationOut], summary="List role-scoped notifications")
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Notification)
        .filter(
            Notification.role == current_user.role,
            or_(Notification.user_id.is_(None), Notification.user_id == current_user.id),
        )
        .order_by(Notification.created_at.desc())
        .all()
    )
    return rows


@router.delete("/clear", summary="Clear notifications for current user/role")
def clear_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    (
        db.query(Notification)
        .filter(
            Notification.role == current_user.role,
            or_(Notification.user_id.is_(None), Notification.user_id == current_user.id),
        )
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"cleared": True}

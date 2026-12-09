from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_roles
from app.models import Branch, Notification, Parcel, Shop, User
from app.routers.manager import _parcel_to_out

router = APIRouter(
    prefix="/api/v1/collector",
    tags=["Collector Operations"],
    dependencies=[Depends(require_roles("collector"))],
)


@router.get("/dashboard", summary="Collector dashboard KPIs and assigned orders")
def get_collector_dashboard(
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    parent_mgr = db.get(User, current_user.parent_manager_id) if current_user.parent_manager_id else None
    orders = db.query(Parcel).filter(Parcel.collector_id == current_user.id).order_by(Parcel.created_at.desc()).all()
    assigned_count = len(orders)
    completed_count = sum(1 for o in orders if o.status == "Delivered")
    pending_count = assigned_count - completed_count
    in_transit_count = sum(
        1 for o in orders if o.status in ("Dispatched", "In Transit", "Reached Destination", "Out for Delivery")
    )
    unread = (
        db.query(Notification)
        .filter(
            Notification.role == "collector",
            Notification.user_id == current_user.id,
            Notification.is_read.is_(False),
        )
        .count()
    )
    return {
        "collector_name": current_user.full_name,
        "parent_manager_name": parent_mgr.full_name if parent_mgr else "Branch Manager",
        "assigned": assigned_count,
        "completed": completed_count,
        "pending": pending_count,
        "in_transit": in_transit_count,
        "unread_notifications": unread,
        "my_assigned_orders": [_parcel_to_out(db, o) for o in orders[:5]],
    }


@router.get("/orders", summary="Collector assigned orders with search and status filter")
def list_collector_orders(
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    orders = db.query(Parcel).filter(Parcel.collector_id == current_user.id).order_by(Parcel.created_at.desc()).all()
    if status and status != "All":
        orders = [o for o in orders if o.status.lower() == status.lower()]
    if q:
        needle = q.strip().lower()
        orders = [
            o
            for o in orders
            if needle in o.tracking_id.lower()
            or needle in o.sender_name.lower()
            or needle in o.receiver_name.lower()
        ]
    return [_parcel_to_out(db, o) for o in orders]


@router.get("/history", summary="Collector order scan history filtered by date range")
def get_collector_history(
    period: str = Query(default="Today"),
    current_user: User = Depends(require_roles("collector")),
    db: Session = Depends(get_db),
):
    orders = db.query(Parcel).filter(Parcel.collector_id == current_user.id).order_by(Parcel.created_at.desc()).all()
    now = datetime.now(timezone.utc)
    if period == "Yesterday":
        cutoff = now - timedelta(days=2)
        orders = [o for o in orders if o.created_at.replace(tzinfo=timezone.utc) >= cutoff]
    elif period == "This Week":
        cutoff = now - timedelta(days=7)
        orders = [o for o in orders if o.created_at.replace(tzinfo=timezone.utc) >= cutoff]
    return [_parcel_to_out(db, o) for o in orders]

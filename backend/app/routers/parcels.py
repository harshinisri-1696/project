from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import Notification, Parcel, ParcelEvent, User
from app.routers.manager import _parcel_to_out
from app.schemas import ParcelOut, QrScanRequest, UpdateParcelStageRequest
from app.services.messaging import dispatch_parcel_notifications

router = APIRouter(prefix="/api/v1/parcels", tags=["Parcels & Tracking"])


def _normalize_tracking(raw: str) -> str:
    cleaned = raw.strip()
    if cleaned.startswith("PERAMMAN:"):
        parts = cleaned.split(":")
        if len(parts) >= 2:
            cleaned = parts[1]
    if not cleaned.startswith("#"):
        cleaned = f"#{cleaned}"
    return cleaned


def _find_scoped_parcel(db: Session, user: User, tracking_id: str) -> Parcel:
    norm = _normalize_tracking(tracking_id)
    parcel = (
        db.query(Parcel)
        .filter((Parcel.tracking_id == norm) | (Parcel.parcel_code == tracking_id.strip()))
        .first()
    )
    if parcel is None:
        raise HTTPException(status_code=404, detail="Parcel not found")
    if user.role == "manager" and parcel.manager_id != user.id and parcel.branch_id != user.branch_id:
        raise HTTPException(status_code=403, detail="Access denied to parcel outside your branch")
    if user.role == "collector" and parcel.collector_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied to parcel not assigned to you")
    return parcel


@router.get("", response_model=list[ParcelOut], summary="List role-scoped parcels with search and filter")
def list_parcels(
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Parcel)
    if current_user.role == "manager":
        query = query.filter(Parcel.branch_id == current_user.branch_id)
    elif current_user.role == "collector":
        query = query.filter(Parcel.collector_id == current_user.id)

    parcels = query.order_by(Parcel.created_at.desc()).all()
    if status and status != "All":
        parcels = [p for p in parcels if p.status.lower() == status.lower()]
    if q:
        needle = q.strip().lower()
        parcels = [
            p
            for p in parcels
            if needle in p.tracking_id.lower()
            or needle in p.sender_name.lower()
            or needle in p.receiver_name.lower()
        ]
    return [_parcel_to_out(db, p) for p in parcels]


@router.get("/by-tracking/{tracking_id}", response_model=ParcelOut, summary="Get parcel details & timeline by Tracking ID")
def get_parcel_by_tracking(
    tracking_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    parcel = _find_scoped_parcel(db, current_user, tracking_id)
    return _parcel_to_out(db, parcel)


@router.post("/scan-qr", response_model=ParcelOut, summary="Verify scanned QR payload or Tracking ID")
def scan_qr(
    payload: QrScanRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    parcel = _find_scoped_parcel(db, current_user, payload.qr_or_tracking_id)
    return _parcel_to_out(db, parcel)


@router.post("/{parcel_id}/update-stage", response_model=ParcelOut, summary="Collector updates parcel operational stage via QR scan")
def update_parcel_stage(
    parcel_id: int,
    payload: UpdateParcelStageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    parcel = db.get(Parcel, parcel_id)
    if parcel is None:
        raise HTTPException(status_code=404, detail="Parcel not found")
    if current_user.role == "collector" and parcel.collector_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the assigned collector can update this parcel")
    if current_user.role == "manager" and parcel.branch_id != current_user.branch_id:
        raise HTTPException(status_code=403, detail="Access denied")

    stage_map = {
        "Collected / Confirmed": ("PARCEL COLLECTED", "Collected"),
        "Collected": ("PARCEL COLLECTED", "Collected"),
        "Dispatched": ("DISPATCHED (QR Scanned)", "Dispatched"),
        "In Transit": ("IN TRANSIT", "In Transit"),
        "Reached Destination": ("REACHED DESTINATION HUB", "Reached Destination"),
        "Out for Delivery": ("OUT FOR DELIVERY", "Out for Delivery"),
        "Delivered": ("DELIVERED / COMPLETED", "Delivered"),
    }
    stage_title, normalized_status = stage_map.get(
        payload.next_status,
        (payload.next_status.upper(), payload.next_status),
    )

    parcel.status = normalized_status
    if normalized_status == "Delivered":
        parcel.delivered_at = datetime.now(timezone.utc)

    db.add(
        ParcelEvent(
            parcel_id=parcel.id,
            stage_title=stage_title,
            status=normalized_status,
            location=payload.location,
            scanned_by_id=current_user.id,
            scanned_by_name=current_user.full_name,
            notes=payload.notes,
        )
    )
    if normalized_status == "Dispatched":
        db.add(
            Notification(
                user_id=parcel.manager_id,
                role="manager",
                kind="parcel_dispatched",
                title="Collector dispatched parcel",
                subtitle=f"{current_user.full_name} scanned {parcel.tracking_id}",
                parcel_tracking_id=parcel.tracking_id,
            )
        )
    dispatch_parcel_notifications(db, parcel, normalized_status)
    db.commit()
    db.refresh(parcel)
    return _parcel_to_out(db, parcel)

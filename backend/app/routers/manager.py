from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_roles
from app.models import (
    Branch,
    Hub,
    Notification,
    Parcel,
    ParcelEvent,
    PricingConfig,
    Shop,
    User,
)
from app.schemas import (
    ChargeCalculationRequest,
    ChargeCalculationResponse,
    ParcelCreateRequest,
    ParcelOut,
)
from app.services.messaging import dispatch_parcel_notifications

router = APIRouter(
    prefix="/api/v1/manager",
    tags=["Manager Operations"],
    dependencies=[Depends(require_roles("manager"))],
)


def _parcel_to_out(db: Session, p: Parcel) -> ParcelOut:
    branch = db.get(Branch, p.branch_id)
    shop = db.get(Shop, p.shop_id) if p.shop_id else None
    mgr = db.get(User, p.manager_id)
    col = db.get(User, p.collector_id) if p.collector_id else None
    return ParcelOut(
        id=p.id,
        parcel_code=p.parcel_code,
        tracking_id=p.tracking_id,
        entry_type=p.entry_type,
        branch_id=p.branch_id,
        branch_name=branch.name if branch else "",
        shop_id=p.shop_id,
        shop_name=shop.name if shop else None,
        manager_id=p.manager_id,
        manager_name=mgr.full_name if mgr else "",
        collector_id=p.collector_id,
        collector_name=col.full_name if col else None,
        collector_phone=col.phone if col else None,
        sender_name=p.sender_name,
        sender_mobile=p.sender_mobile,
        sender_address=p.sender_address,
        receiver_name=p.receiver_name,
        receiver_mobile=p.receiver_mobile,
        destination_type=p.destination_type,
        destination_hub_id=p.destination_hub_id,
        destination_label=p.destination_label,
        destination_address=p.destination_address,
        product_type=p.product_type,
        product_description=p.product_description,
        quantity=p.quantity,
        weight_kg=p.weight_kg,
        length_cm=p.length_cm,
        width_cm=p.width_cm,
        height_cm=p.height_cm,
        category=p.category,
        rate_per_kg=p.rate_per_kg,
        base_charge=p.base_charge,
        additional_charge=p.additional_charge,
        total_charge=p.total_charge,
        status=p.status,
        qr_payload=p.qr_payload,
        qr_ready=p.qr_ready,
        assigned_at=p.assigned_at,
        delivered_at=p.delivered_at,
        created_at=p.created_at,
        events=p.events,
    )


def _calculate_charge(db: Session, payload: ChargeCalculationRequest) -> ChargeCalculationResponse:
    cfg = db.query(PricingConfig).first() or PricingConfig()
    rate_map = {
        "Small": cfg.small_rate,
        "Medium": cfg.medium_rate,
        "Large": cfg.large_rate,
    }
    rate = rate_map.get(payload.category, cfg.medium_rate)
    base_charge = max(cfg.min_charge, round(payload.weight_kg * rate, 2))
    total_charge = round(base_charge + payload.additional_charge, 2)
    within_limits = payload.weight_kg <= cfg.max_weight_kg
    limit_message = None if within_limits else f"Exceeds max weight limit of {cfg.max_weight_kg} kg"
    return ChargeCalculationResponse(
        category=payload.category,
        rate_per_kg=rate,
        base_charge=base_charge,
        additional_charge=payload.additional_charge,
        total_charge=total_charge,
        within_limits=within_limits,
        limit_message=limit_message,
    )


@router.get("/dashboard", summary="Manager dashboard KPIs, assigned shops, and collectors")
def get_manager_dashboard(
    current_user: User = Depends(require_roles("manager")),
    db: Session = Depends(get_db),
):
    branch = db.get(Branch, current_user.branch_id) if current_user.branch_id else None
    parcels = db.query(Parcel).filter(Parcel.manager_id == current_user.id).all()
    total_orders = len(parcels)
    completed = sum(1 for p in parcels if p.status == "Delivered")
    in_transit = sum(
        1 for p in parcels if p.status in ("Dispatched", "In Transit", "Reached Destination", "Out for Delivery")
    )
    pending = total_orders - completed - in_transit
    today_collect = sum(1 for p in parcels if p.status in ("Order Placed", "Pending", "Assigned", "Packed"))

    shops = db.query(Shop).filter(Shop.manager_id == current_user.id).all()
    collectors = db.query(User).filter(User.parent_manager_id == current_user.id, User.role == "collector").all()
    col_items = []
    for c in collectors:
        c_orders = db.query(Parcel).filter(Parcel.collector_id == c.id).all()
        done = sum(1 for o in c_orders if o.status == "Delivered")
        col_items.append(
            {
                "id": c.id,
                "full_name": c.full_name,
                "phone": c.phone,
                "status": c.status,
                "assigned_count": len(c_orders),
                "done_count": done,
                "pending_count": len(c_orders) - done,
            }
        )

    unread = (
        db.query(Notification)
        .filter(
            Notification.role == "manager",
            Notification.user_id == current_user.id,
            Notification.is_read.is_(False),
        )
        .count()
    )

    return {
        "manager_name": current_user.full_name,
        "branch_id": branch.id if branch else None,
        "branch_name": branch.name if branch else "Unassigned",
        "branch_code": branch.code if branch else "",
        "total_orders": total_orders,
        "completed": completed,
        "pending": pending,
        "collectors_count": len(collectors),
        "today_collect": today_collect,
        "in_transit": in_transit,
        "unread_notifications": unread,
        "assigned_shops": [
            {
                "id": s.id,
                "code": s.code,
                "name": s.name,
                "address": s.address,
                "mobile": s.mobile,
                "owner_name": s.owner_name,
                "pickup_hours": s.pickup_hours,
                "area": s.area,
                "status": s.status,
            }
            for s in shops
        ],
        "collectors": col_items,
    }


@router.get("/branch", summary="Manager branch & mapped shops details")
def get_my_branch(
    current_user: User = Depends(require_roles("manager")),
    db: Session = Depends(get_db),
):
    if not current_user.branch_id:
        raise HTTPException(status_code=404, detail="No branch assigned")
    branch = db.get(Branch, current_user.branch_id)
    shops = db.query(Shop).filter(Shop.branch_id == branch.id).all()
    return {
        "branch": {
            "id": branch.id,
            "name": branch.name,
            "code": branch.code,
            "status": branch.status,
            "address": branch.address,
            "mobile": branch.mobile,
            "timings": branch.timings,
        },
        "shops": [
            {
                "id": s.id,
                "code": s.code,
                "name": s.name,
                "area": s.area,
                "address": s.address,
                "owner_name": s.owner_name,
                "mobile": s.mobile,
                "pickup_hours": s.pickup_hours,
                "status": s.status,
            }
            for s in shops
        ],
    }


@router.get("/collectors", summary="List collectors under this manager")
def list_my_collectors(
    current_user: User = Depends(require_roles("manager")),
    db: Session = Depends(get_db),
):
    collectors = db.query(User).filter(User.parent_manager_id == current_user.id, User.role == "collector").all()
    items = []
    for c in collectors:
        orders = db.query(Parcel).filter(Parcel.collector_id == c.id).all()
        completed = sum(1 for o in orders if o.status == "Delivered")
        items.append(
            {
                "id": c.id,
                "full_name": c.full_name,
                "phone": c.phone,
                "status": c.status,
                "assigned_count": len(orders),
                "completed_count": completed,
                "pending_count": len(orders) - completed,
            }
        )
    return items


@router.get("/collectors/{collector_id}/orders", summary="Assigned order details for a specific collector")
def get_collector_orders(
    collector_id: int,
    current_user: User = Depends(require_roles("manager")),
    db: Session = Depends(get_db),
):
    col = db.get(User, collector_id)
    if col is None or col.role != "collector" or col.parent_manager_id != current_user.id:
        raise HTTPException(status_code=404, detail="Collector not found under your branch")
    orders = db.query(Parcel).filter(Parcel.collector_id == col.id).order_by(Parcel.created_at.desc()).all()
    completed = sum(1 for o in orders if o.status == "Delivered")
    return {
        "collector": {
            "id": col.id,
            "full_name": col.full_name,
            "phone": col.phone,
            "status": col.status,
            "assigned_count": len(orders),
            "pending_count": len(orders) - completed,
        },
        "orders": [_parcel_to_out(db, o) for o in orders],
    }


@router.get("/registration-options", summary="Active hubs, shops, pricing, and collectors for parcel registration")
def get_registration_options(
    current_user: User = Depends(require_roles("manager")),
    db: Session = Depends(get_db),
):
    branch = db.get(Branch, current_user.branch_id) if current_user.branch_id else None
    hubs = db.query(Hub).filter(Hub.status == "Active").all()
    shops = db.query(Shop).filter(Shop.manager_id == current_user.id).all()
    collectors = db.query(User).filter(User.parent_manager_id == current_user.id, User.role == "collector", User.status == "Active").all()
    cfg = db.query(PricingConfig).first() or PricingConfig()
    col_items = []
    for c in collectors:
        orders = db.query(Parcel).filter(Parcel.collector_id == c.id).all()
        pending = sum(1 for o in orders if o.status != "Delivered")
        col_items.append(
            {
                "id": c.id,
                "full_name": c.full_name,
                "phone": c.phone,
                "assigned_count": len(orders),
                "pending_count": pending,
            }
        )
    return {
        "branch": {
            "id": branch.id if branch else None,
            "name": branch.name if branch else "Chennai Main Hub",
            "code": branch.code if branch else "CHN-01",
            "address": branch.address if branch else "",
        },
        "hubs": [
            {"id": h.id, "name": h.name, "city": h.city, "address": h.address, "mobile": h.mobile}
            for h in hubs
        ],
        "shops": [
            {"id": s.id, "name": s.name, "address": s.address, "mobile": s.mobile}
            for s in shops
        ],
        "collectors": col_items,
        "pricing": {
            "product_types": [p.strip() for p in cfg.product_types.split(",") if p.strip()],
            "small_rate": cfg.small_rate,
            "medium_rate": cfg.medium_rate,
            "large_rate": cfg.large_rate,
            "handling_charge": cfg.handling_charge,
            "max_weight_kg": cfg.max_weight_kg,
            "min_charge": cfg.min_charge,
            "max_dimensions_cm": cfg.max_dimensions_cm,
        },
    }


@router.post("/parcels/calculate-charge", response_model=ChargeCalculationResponse, summary="Calculate Admin-locked parcel charge")
def calculate_charge(payload: ChargeCalculationRequest, db: Session = Depends(get_db)):
    return _calculate_charge(db, payload)


@router.post("/parcels", response_model=ParcelOut, status_code=201, summary="Place parcel order & generate QR")
def create_parcel(
    payload: ParcelCreateRequest,
    current_user: User = Depends(require_roles("manager")),
    db: Session = Depends(get_db),
):
    if not current_user.branch_id:
        raise HTTPException(status_code=400, detail="Manager is not assigned to a branch")
    branch = db.get(Branch, current_user.branch_id)
    charge = _calculate_charge(
        db,
        ChargeCalculationRequest(
            weight_kg=payload.weight_kg,
            length_cm=payload.length_cm,
            width_cm=payload.width_cm,
            height_cm=payload.height_cm,
            category=payload.category,
            additional_charge=payload.additional_charge,
        ),
    )
    if not charge.within_limits:
        raise HTTPException(status_code=400, detail=charge.limit_message)

    seq = db.query(Parcel).count() + 101
    branch_code = branch.code if branch else "SVK_MPT"
    tracking_id = f"#{branch_code}_{seq:06d}"
    parcel_code = f"PRC-{8840 + seq}"
    now = datetime.now(timezone.utc)
    initial_status = "Assigned" if payload.collector_id else "Order Placed"

    parcel = Parcel(
        parcel_code=parcel_code,
        tracking_id=tracking_id,
        entry_type=payload.entry_type,
        branch_id=current_user.branch_id,
        shop_id=payload.shop_id,
        manager_id=current_user.id,
        collector_id=payload.collector_id,
        sender_name=payload.sender_name,
        sender_mobile=payload.sender_mobile,
        sender_address=payload.sender_address,
        receiver_name=payload.receiver_name,
        receiver_mobile=payload.receiver_mobile,
        destination_type=payload.destination_type,
        destination_hub_id=payload.destination_hub_id,
        destination_label=payload.destination_label,
        destination_address=payload.destination_address,
        product_type=payload.product_type,
        product_description=payload.product_description,
        quantity=payload.quantity,
        weight_kg=payload.weight_kg,
        length_cm=payload.length_cm,
        width_cm=payload.width_cm,
        height_cm=payload.height_cm,
        category=payload.category,
        rate_per_kg=charge.rate_per_kg,
        base_charge=charge.base_charge,
        additional_charge=charge.additional_charge,
        total_charge=charge.total_charge,
        status=initial_status,
        qr_payload=f"PERAMMAN:{tracking_id}:{parcel_code}",
        qr_ready=True,
        assigned_at=now if payload.collector_id else None,
    )
    db.add(parcel)
    db.flush()

    db.add(
        ParcelEvent(
            parcel_id=parcel.id,
            stage_title="ORDER PLACED",
            status="Order Placed",
            location=branch.name if branch else "Branch Office",
            scanned_by_id=current_user.id,
            scanned_by_name=current_user.full_name,
            notes="Order Placed & Started by Manager",
        )
    )
    if payload.collector_id:
        db.add(
            Notification(
                user_id=payload.collector_id,
                role="collector",
                kind="parcel_new",
                title="New order assigned",
                subtitle=f"{tracking_id} • {payload.sender_name}",
                parcel_tracking_id=tracking_id,
            )
        )

    db.add(
        Notification(
            user_id=current_user.id,
            role="manager",
            kind="parcel_new",
            title="Order placed & QR ready",
            subtitle=f"{tracking_id} • {payload.sender_name}",
            parcel_tracking_id=tracking_id,
        )
    )

    dispatch_parcel_notifications(db, parcel, "Order Placed")
    db.commit()
    db.refresh(parcel)
    return _parcel_to_out(db, parcel)


@router.get("/reports", summary="Manager shop history report")
def get_shop_history(
    current_user: User = Depends(require_roles("manager")),
    db: Session = Depends(get_db),
):
    parcels = db.query(Parcel).filter(Parcel.manager_id == current_user.id).all()
    total = len(parcels)
    delivered = sum(1 for p in parcels if p.status == "Delivered")
    dispatched = sum(1 for p in parcels if p.status in ("Dispatched", "In Transit", "Reached Destination", "Out for Delivery"))
    pending = total - delivered - dispatched

    shops = db.query(Shop).filter(Shop.manager_id == current_user.id).all()
    by_shop = []
    for s in shops:
        s_parcels = [p for p in parcels if p.shop_id == s.id]
        s_del = sum(1 for p in s_parcels if p.status == "Delivered")
        s_disp = sum(1 for p in s_parcels if p.status in ("Dispatched", "In Transit", "Reached Destination", "Out for Delivery"))
        s_pend = len(s_parcels) - s_del - s_disp
        branch = db.get(Branch, s.branch_id) if s.branch_id else None
        by_shop.append(
            {
                "shop_id": s.id,
                "shop_name": s.name,
                "branch_name": branch.name if branch else "",
                "total": len(s_parcels),
                "delivered": s_del,
                "dispatched": s_disp,
                "pending": s_pend,
            }
        )

    return {
        "total": total,
        "delivered": delivered,
        "dispatched": dispatched,
        "pending": pending,
        "shops": by_shop,
    }

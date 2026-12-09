from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import hash_password, require_roles
from app.models import (
    Branch,
    Hub,
    MessageConfig,
    Notification,
    NotificationLog,
    Parcel,
    PricingConfig,
    Shop,
    User,
)
from app.schemas import (
    AssignShopsRequest,
    BranchCreate,
    BranchOut,
    CollectorCreate,
    CollectorUpdate,
    HubCreate,
    HubOut,
    ManagerCreate,
    ManagerUpdate,
    MessageConfigOut,
    MessageConfigUpdate,
    NotificationLogOut,
    PricingConfigOut,
    PricingConfigUpdate,
    ShopCreate,
    ShopOut,
)

router = APIRouter(
    prefix="/api/v1/admin",
    tags=["Admin Management"],
    dependencies=[Depends(require_roles("admin"))],
)


def _branch_to_out(db: Session, b: Branch) -> BranchOut:
    return BranchOut(
        id=b.id,
        name=b.name,
        code=b.code,
        status=b.status,
        mobile=b.mobile,
        email=b.email,
        address=b.address,
        city=b.city,
        pincode=b.pincode,
        timings=b.timings,
        managers_count=db.query(User).filter(User.branch_id == b.id, User.role == "manager").count(),
        collectors_count=db.query(User).filter(User.branch_id == b.id, User.role == "collector").count(),
        shops_count=db.query(Shop).filter(Shop.branch_id == b.id).count(),
    )


def _shop_to_out(db: Session, s: Shop) -> ShopOut:
    branch = db.get(Branch, s.branch_id) if s.branch_id else None
    mgr = db.get(User, s.manager_id) if s.manager_id else None
    return ShopOut(
        id=s.id,
        code=s.code,
        name=s.name,
        owner_name=s.owner_name,
        mobile=s.mobile,
        address=s.address,
        area=s.area,
        pickup_hours=s.pickup_hours,
        status=s.status,
        branch_id=s.branch_id,
        manager_id=s.manager_id,
        branch_name=branch.name if branch else None,
        branch_code=branch.code if branch else None,
        manager_name=mgr.full_name if mgr else None,
    )


@router.get("/dashboard", summary="Admin dashboard KPIs and recent activities")
def get_admin_dashboard(db: Session = Depends(get_db)):
    total_orders = db.query(Parcel).count()
    completed = db.query(Parcel).filter(Parcel.status == "Delivered").count()
    in_transit = db.query(Parcel).filter(Parcel.status.in_(["Dispatched", "In Transit", "Reached Destination", "Out for Delivery"])).count()
    pending = total_orders - completed - in_transit

    recent_parcels = db.query(Parcel).order_by(Parcel.created_at.desc()).limit(6).all()
    activities = []
    for p in recent_parcels:
        mgr = db.get(User, p.manager_id)
        col = db.get(User, p.collector_id) if p.collector_id else None
        if p.status == "Delivered":
            activities.append(
                {
                    "type": "delivered",
                    "title": "Delivered by Collector",
                    "subtitle": f"{p.tracking_id}  •  {col.full_name if col else 'Collector'}",
                    "time": p.delivered_at or p.created_at,
                    "tracking_id": p.tracking_id,
                }
            )
        else:
            activities.append(
                {
                    "type": "placed",
                    "title": "New Parcel Placed",
                    "subtitle": f"{p.tracking_id}  •  Mgr: {mgr.full_name if mgr else 'Manager'}",
                    "time": p.created_at,
                    "tracking_id": p.tracking_id,
                }
            )

    unread_notifications = (
        db.query(Notification)
        .filter(Notification.role == "admin", Notification.is_read.is_(False))
        .count()
    )

    return {
        "branches": db.query(Branch).count(),
        "managers": db.query(User).filter(User.role == "manager").count(),
        "collectors": db.query(User).filter(User.role == "collector").count(),
        "shops": db.query(Shop).count(),
        "hubs": db.query(Hub).count(),
        "total_orders": total_orders,
        "completed": completed,
        "pending": pending,
        "in_transit": in_transit,
        "unread_notifications": unread_notifications,
        "recent_activities": activities,
    }


@router.get("/branches", response_model=list[BranchOut], summary="List all branches")
def list_branches(db: Session = Depends(get_db)):
    branches = db.query(Branch).order_by(Branch.id.asc()).all()
    return [_branch_to_out(db, b) for b in branches]


@router.post("/branches", response_model=BranchOut, status_code=201, summary="Create branch (Wizard Step 1)")
def create_branch(payload: BranchCreate, db: Session = Depends(get_db)):
    if db.query(Branch).filter(Branch.code == payload.code.strip()).first():
        raise HTTPException(status_code=400, detail="Branch code already exists")
    branch = Branch(**payload.model_dump())
    db.add(branch)
    db.commit()
    db.refresh(branch)
    return _branch_to_out(db, branch)


@router.get("/branches/{branch_id}", summary="Branch details with managers under this branch")
def get_branch_details(branch_id: int, db: Session = Depends(get_db)):
    branch = db.get(Branch, branch_id)
    if branch is None:
        raise HTTPException(status_code=404, detail="Branch not found")
    managers = db.query(User).filter(User.branch_id == branch_id, User.role == "manager").all()
    mgr_items = []
    for m in managers:
        shops_cnt = db.query(Shop).filter(Shop.manager_id == m.id).count()
        cols_cnt = db.query(User).filter(User.parent_manager_id == m.id, User.role == "collector").count()
        mgr_items.append(
            {
                "id": m.id,
                "full_name": m.full_name,
                "phone": m.phone,
                "login_id": m.login_id,
                "status": m.status,
                "shops_count": shops_cnt,
                "collectors_count": cols_cnt,
            }
        )
    return {"branch": _branch_to_out(db, branch), "managers": mgr_items}


@router.post("/branches/{branch_id}/assign-shops", summary="Assign existing shops to branch (Wizard Step 4)")
def assign_shops_to_branch(branch_id: int, payload: AssignShopsRequest, db: Session = Depends(get_db)):
    branch = db.get(Branch, branch_id)
    if branch is None:
        raise HTTPException(status_code=404, detail="Branch not found")
    updated = 0
    for sid in payload.shop_ids:
        shop = db.get(Shop, sid)
        if shop:
            shop.branch_id = branch.id
            if payload.manager_id:
                shop.manager_id = payload.manager_id
            updated += 1
    db.commit()
    return {"assigned_count": updated, "branch_id": branch_id}


@router.get("/hubs", response_model=list[HubOut], summary="List delivery hubs")
def list_hubs(db: Session = Depends(get_db)):
    return db.query(Hub).order_by(Hub.id.asc()).all()


@router.post("/hubs", response_model=HubOut, status_code=201, summary="Create delivery hub")
def create_hub(payload: HubCreate, db: Session = Depends(get_db)):
    hub = Hub(**payload.model_dump())
    db.add(hub)
    db.commit()
    db.refresh(hub)
    return hub


@router.put("/hubs/{hub_id}", response_model=HubOut, summary="Update delivery hub")
def update_hub(hub_id: int, payload: HubCreate, db: Session = Depends(get_db)):
    hub = db.get(Hub, hub_id)
    if hub is None:
        raise HTTPException(status_code=404, detail="Hub not found")
    for k, v in payload.model_dump().items():
        setattr(hub, k, v)
    db.commit()
    db.refresh(hub)
    return hub


@router.get("/shops", response_model=list[ShopOut], summary="List shops")
def list_shops(db: Session = Depends(get_db)):
    shops = db.query(Shop).order_by(Shop.id.asc()).all()
    return [_shop_to_out(db, s) for s in shops]


@router.post("/shops", response_model=ShopOut, status_code=201, summary="Create shop")
def create_shop(payload: ShopCreate, db: Session = Depends(get_db)):
    data = payload.model_dump()
    if not data.get("code"):
        data["code"] = f"SHP-SVK-{db.query(Shop).count() + 1:02d}"
    shop = Shop(**data)
    db.add(shop)
    db.commit()
    db.refresh(shop)
    return _shop_to_out(db, shop)


@router.put("/shops/{shop_id}", response_model=ShopOut, summary="Update shop")
def update_shop(shop_id: int, payload: ShopCreate, db: Session = Depends(get_db)):
    shop = db.get(Shop, shop_id)
    if shop is None:
        raise HTTPException(status_code=404, detail="Shop not found")
    for k, v in payload.model_dump().items():
        if k == "code" and not v:
            continue
        setattr(shop, k, v)
    db.commit()
    db.refresh(shop)
    return _shop_to_out(db, shop)


@router.delete("/shops/{shop_id}", summary="Delete shop")
def delete_shop(shop_id: int, db: Session = Depends(get_db)):
    shop = db.get(Shop, shop_id)
    if shop is None:
        raise HTTPException(status_code=404, detail="Shop not found")
    db.delete(shop)
    db.commit()
    return {"deleted": True}


@router.get("/managers", summary="List and search managers")
def list_managers(q: str | None = Query(default=None), db: Session = Depends(get_db)):
    query = db.query(User).filter(User.role == "manager")
    if q:
        like = f"%{q.strip()}%"
        branch_ids = [b.id for b in db.query(Branch).filter(Branch.name.ilike(like)).all()]
        query = query.filter(
            or_(
                User.full_name.ilike(like),
                User.login_id.ilike(like),
                User.branch_id.in_(branch_ids) if branch_ids else False,
            )
        )
    managers = query.order_by(User.id.asc()).all()
    items = []
    for m in managers:
        branch = db.get(Branch, m.branch_id) if m.branch_id else None
        cols_count = db.query(User).filter(User.parent_manager_id == m.id, User.role == "collector").count()
        items.append(
            {
                "id": m.id,
                "full_name": m.full_name,
                "phone": m.phone,
                "login_id": m.login_id,
                "email": m.email,
                "status": m.status,
                "branch_id": m.branch_id,
                "branch_name": branch.name if branch else None,
                "branch_code": branch.code if branch else None,
                "collectors_count": cols_count,
            }
        )
    return items


@router.get("/managers/{manager_id}", summary="Manager details with assigned shops and collectors")
def get_manager_details(manager_id: int, db: Session = Depends(get_db)):
    m = db.get(User, manager_id)
    if m is None or m.role != "manager":
        raise HTTPException(status_code=404, detail="Manager not found")
    branch = db.get(Branch, m.branch_id) if m.branch_id else None
    shops = db.query(Shop).filter(Shop.manager_id == m.id).all()
    collectors = db.query(User).filter(User.parent_manager_id == m.id, User.role == "collector").all()
    total_orders = db.query(Parcel).filter(Parcel.manager_id == m.id).count()
    completed = db.query(Parcel).filter(Parcel.manager_id == m.id, Parcel.status == "Delivered").count()
    pending = total_orders - completed
    col_items = []
    for c in collectors:
        cnt = db.query(Parcel).filter(Parcel.collector_id == c.id).count()
        col_items.append(
            {
                "id": c.id,
                "full_name": c.full_name,
                "phone": c.phone,
                "login_id": c.login_id,
                "status": c.status,
                "orders_count": cnt,
            }
        )
    return {
        "manager": {
            "id": m.id,
            "full_name": m.full_name,
            "phone": m.phone,
            "login_id": m.login_id,
            "email": m.email,
            "status": m.status,
            "branch_id": m.branch_id,
            "branch_name": branch.name if branch else None,
            "branch_code": branch.code if branch else None,
            "total_orders": total_orders,
            "completed": completed,
            "pending": pending,
        },
        "assigned_shops": [_shop_to_out(db, s) for s in shops],
        "collectors": col_items,
    }


@router.post("/managers", status_code=201, summary="Create manager")
def create_manager(payload: ManagerCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.login_id == payload.login_id.strip()).first():
        raise HTTPException(status_code=400, detail="Login ID already exists")
    mgr = User(
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        login_id=payload.login_id.strip(),
        email=payload.email.strip() if payload.email else None,
        password_hash=hash_password(payload.password),
        role="manager",
        status=payload.status,
        branch_id=payload.branch_id,
    )
    db.add(mgr)
    db.flush()
    if payload.shop_id:
        shop = db.get(Shop, payload.shop_id)
        if shop:
            shop.manager_id = mgr.id
            if mgr.branch_id:
                shop.branch_id = mgr.branch_id
    db.commit()
    db.refresh(mgr)
    return {"id": mgr.id, "full_name": mgr.full_name, "login_id": mgr.login_id, "status": mgr.status}


@router.put("/managers/{manager_id}", summary="Update manager")
def update_manager(manager_id: int, payload: ManagerUpdate, db: Session = Depends(get_db)):
    mgr = db.get(User, manager_id)
    if mgr is None or mgr.role != "manager":
        raise HTTPException(status_code=404, detail="Manager not found")
    if payload.full_name is not None:
        mgr.full_name = payload.full_name
    if payload.phone is not None:
        mgr.phone = payload.phone
    if payload.login_id is not None:
        mgr.login_id = payload.login_id
    if payload.email is not None:
        mgr.email = payload.email or None
    if payload.password:
        mgr.password_hash = hash_password(payload.password)
    if payload.branch_id is not None:
        mgr.branch_id = payload.branch_id
    if payload.status is not None:
        mgr.status = payload.status
    if payload.shop_id is not None:
        shop = db.get(Shop, payload.shop_id)
        if shop:
            shop.manager_id = mgr.id
    db.commit()
    return {"id": mgr.id, "full_name": mgr.full_name, "status": mgr.status}


@router.delete("/managers/{manager_id}", summary="Delete manager")
def delete_manager(manager_id: int, db: Session = Depends(get_db)):
    mgr = db.get(User, manager_id)
    if mgr is None or mgr.role != "manager":
        raise HTTPException(status_code=404, detail="Manager not found")
    db.delete(mgr)
    db.commit()
    return {"deleted": True}


@router.get("/collectors/{collector_id}", summary="Collector details and assigned orders")
def get_collector_details(collector_id: int, db: Session = Depends(get_db)):
    col = db.get(User, collector_id)
    if col is None or col.role != "collector":
        raise HTTPException(status_code=404, detail="Collector not found")
    branch = db.get(Branch, col.branch_id) if col.branch_id else None
    parent_mgr = db.get(User, col.parent_manager_id) if col.parent_manager_id else None
    orders = db.query(Parcel).filter(Parcel.collector_id == col.id).order_by(Parcel.created_at.desc()).all()
    return {
        "collector": {
            "id": col.id,
            "full_name": col.full_name,
            "phone": col.phone,
            "login_id": col.login_id,
            "status": col.status,
            "branch_id": col.branch_id,
            "branch_name": branch.name if branch else None,
            "parent_manager_id": col.parent_manager_id,
            "parent_manager_name": parent_mgr.full_name if parent_mgr else None,
        },
        "assigned_orders": [
            {
                "id": o.id,
                "tracking_id": o.tracking_id,
                "sender_name": o.sender_name,
                "destination_label": o.destination_label,
                "status": o.status,
            }
            for o in orders
        ],
    }


@router.post("/collectors", status_code=201, summary="Create collector")
def create_collector(payload: CollectorCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.login_id == payload.login_id.strip()).first():
        raise HTTPException(status_code=400, detail="Login ID already exists")
    col = User(
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        login_id=payload.login_id.strip(),
        email=payload.email.strip() if payload.email else None,
        password_hash=hash_password(payload.password),
        role="collector",
        status=payload.status,
        branch_id=payload.branch_id,
        parent_manager_id=payload.parent_manager_id,
    )
    db.add(col)
    db.commit()
    db.refresh(col)
    return {"id": col.id, "full_name": col.full_name, "login_id": col.login_id, "status": col.status}


@router.put("/collectors/{collector_id}", summary="Update collector")
def update_collector(collector_id: int, payload: CollectorUpdate, db: Session = Depends(get_db)):
    col = db.get(User, collector_id)
    if col is None or col.role != "collector":
        raise HTTPException(status_code=404, detail="Collector not found")
    if payload.full_name is not None:
        col.full_name = payload.full_name
    if payload.phone is not None:
        col.phone = payload.phone
    if payload.login_id is not None:
        col.login_id = payload.login_id
    if payload.password:
        col.password_hash = hash_password(payload.password)
    if payload.branch_id is not None:
        col.branch_id = payload.branch_id
    if payload.parent_manager_id is not None:
        col.parent_manager_id = payload.parent_manager_id
    if payload.status is not None:
        col.status = payload.status
    db.commit()
    return {"id": col.id, "full_name": col.full_name, "status": col.status}


@router.delete("/collectors/{collector_id}", summary="Delete collector")
def delete_collector(collector_id: int, db: Session = Depends(get_db)):
    col = db.get(User, collector_id)
    if col is None or col.role != "collector":
        raise HTTPException(status_code=404, detail="Collector not found")
    db.delete(col)
    db.commit()
    return {"deleted": True}


@router.get("/pricing", response_model=PricingConfigOut, summary="Get pricing & limits configuration")
def get_pricing_config(db: Session = Depends(get_db)):
    cfg = db.query(PricingConfig).first()
    if cfg is None:
        cfg = PricingConfig()
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


@router.put("/pricing", response_model=PricingConfigOut, summary="Update pricing & limits configuration")
def update_pricing_config(payload: PricingConfigUpdate, db: Session = Depends(get_db)):
    cfg = db.query(PricingConfig).first()
    if cfg is None:
        cfg = PricingConfig()
        db.add(cfg)
    for k, v in payload.model_dump().items():
        setattr(cfg, k, v)
    db.commit()
    db.refresh(cfg)
    return cfg


@router.get("/message-config", response_model=MessageConfigOut, summary="Get SMS/WhatsApp message template config")
def get_message_config(db: Session = Depends(get_db)):
    cfg = db.query(MessageConfig).first()
    if cfg is None:
        cfg = MessageConfig()
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


@router.put("/message-config", response_model=MessageConfigOut, summary="Update SMS/WhatsApp message template config")
def update_message_config(payload: MessageConfigUpdate, db: Session = Depends(get_db)):
    cfg = db.query(MessageConfig).first()
    if cfg is None:
        cfg = MessageConfig()
        db.add(cfg)
    for k, v in payload.model_dump().items():
        setattr(cfg, k, v)
    db.commit()
    db.refresh(cfg)
    return cfg


@router.get("/message-logs", response_model=list[NotificationLogOut], summary="Inspect SMS/WhatsApp provider dispatch logs")
def list_message_logs(db: Session = Depends(get_db)):
    return db.query(NotificationLog).order_by(NotificationLog.created_at.desc()).limit(100).all()


@router.post("/message-logs/{log_id}/approve", summary="Approve and dispatch queued SMS/WhatsApp message")
def approve_message_log(log_id: int, db: Session = Depends(get_db)):
    log = db.get(NotificationLog, log_id)
    if log is None:
        raise HTTPException(status_code=404, detail="Message log not found")
    log.provider_status = "Approved & Dispatched"
    db.commit()
    return {"id": log.id, "provider_status": log.provider_status}


@router.get("/reports", summary="Admin parcel & branch-wise summary report")
def get_admin_reports(db: Session = Depends(get_db)):
    parcels = db.query(Parcel).all()
    total = len(parcels)
    delivered = sum(1 for p in parcels if p.status == "Delivered")
    dispatched = sum(1 for p in parcels if p.status in ("Dispatched", "In Transit", "Reached Destination", "Out for Delivery"))
    returned = sum(1 for p in parcels if p.status == "Returned")
    pending = total - delivered - dispatched - returned

    branches = db.query(Branch).order_by(Branch.id.asc()).all()
    branch_summary = []
    for b in branches:
        b_count = sum(1 for p in parcels if p.branch_id == b.id)
        pct = round((b_count / total) * 100) if total else 0
        branch_summary.append({"branch_id": b.id, "branch_name": b.name, "count": b_count, "percentage": pct})

    return {
        "total": total,
        "dispatched": dispatched,
        "delivered": delivered,
        "returned": returned,
        "pending": pending,
        "branch_summary": branch_summary,
    }

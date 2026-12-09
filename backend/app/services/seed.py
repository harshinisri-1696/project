from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Branch,
    Hub,
    MessageConfig,
    Notification,
    Parcel,
    ParcelEvent,
    PricingConfig,
    Shop,
    User,
)


def seed_demo_data(db: Session) -> None:
    if db.query(User).count() > 0:
        return

    now = datetime.now(timezone.utc)

    # 1. Branches
    per_office = Branch(
        name="PER OFFICE",
        code="SVK_PER",
        status="Active",
        mobile="+91 98421 11001",
        email="per.branch@perammanparcel.in",
        address="18 Main Road, Sivakasi, TN 626123",
        city="Sivakasi",
        pincode="626123",
        timings="08:00 AM – 09:00 PM",
    )
    mpt_office = Branch(
        name="MPT OFFICE",
        code="SVK_MPT",
        status="Active",
        mobile="+91 94431 22011",
        email="mpt.branch@perammanparcel.in",
        address="42 Bypass Road, Sivakasi, TN 626123",
        city="Sivakasi",
        pincode="626123",
        timings="08:00 AM – 09:00 PM",
    )
    spt_office = Branch(
        name="SPT OFFICE",
        code="SVK_SPT",
        status="Active",
        mobile="+91 94431 33022",
        email="spt.branch@perammanparcel.in",
        address="12 Sattur Road, Sivakasi, TN 626123",
        city="Sivakasi",
        pincode="626123",
        timings="08:00 AM – 09:00 PM",
    )
    db.add_all([per_office, mpt_office, spt_office])
    db.flush()

    # 2. Users (Admin, Managers, Collectors)
    admin = User(
        login_id="admin@peramman.com",
        email="admin@peramman.com",
        phone="+91 98421 00100",
        full_name="Admin User",
        password_hash=hash_password("admin1234"),
        role="admin",
        status="Active",
        hq_name="Sivakasi Main Hub",
        last_login_at=now - timedelta(hours=1),
    )
    mgr_karthik = User(
        login_id="M01_karthik",
        email="manager@peramman.com",
        phone="+91 98422 55102",
        full_name="Karthik R.",
        password_hash=hash_password("manager123"),
        role="manager",
        status="Active",
        branch_id=mpt_office.id,
        last_login_at=now - timedelta(hours=2),
    )
    mgr_prakash = User(
        login_id="M02_prakash",
        email="prakash@peramman.com",
        phone="+91 98422 55103",
        full_name="Prakash V.",
        password_hash=hash_password("manager123"),
        role="manager",
        status="Active",
        branch_id=mpt_office.id,
    )
    mgr_suresh = User(
        login_id="M03_suresh",
        email="suresh@peramman.com",
        phone="+91 98422 55104",
        full_name="Suresh M.",
        password_hash=hash_password("manager123"),
        role="manager",
        status="Inactive",
        branch_id=per_office.id,
    )
    mgr_manikandan = User(
        login_id="M04_manikandan",
        email="manikandan@peramman.com",
        phone="+91 98422 55105",
        full_name="Manikandan S.",
        password_hash=hash_password("manager123"),
        role="manager",
        status="Active",
        branch_id=spt_office.id,
    )
    db.add_all([admin, mgr_karthik, mgr_prakash, mgr_suresh, mgr_manikandan])
    db.flush()

    col_aravind = User(
        login_id="aravind_col",
        email="aravind@peramman.com",
        phone="+91 98421 77650",
        full_name="Aravind S.",
        password_hash=hash_password("collector123"),
        role="collector",
        status="Active",
        branch_id=mpt_office.id,
        parent_manager_id=mgr_karthik.id,
    )
    col_vignesh = User(
        login_id="COL-M01-05",
        email="vignesh@peramman.com",
        phone="+91 94430 11223",
        full_name="Vignesh K.",
        password_hash=hash_password("collector123"),
        role="collector",
        status="Active",
        branch_id=mpt_office.id,
        parent_manager_id=mgr_karthik.id,
    )
    col_kumar = User(
        login_id="COL-PER-01",
        email="kumar@peramman.com",
        phone="+91 94430 11229",
        full_name="Kumar T.",
        password_hash=hash_password("collector123"),
        role="collector",
        status="Active",
        branch_id=per_office.id,
        parent_manager_id=mgr_suresh.id,
    )
    db.add_all([col_aravind, col_vignesh, col_kumar])
    db.flush()

    # 3. Hubs
    hub_madurai = Hub(
        name="Madurai Point Hub",
        city="Madurai",
        mobile="+91 94431 22890",
        address="42 West Masi Street, Madurai, TN 625001",
        status="Active",
    )
    hub_cbe = Hub(
        name="Coimbatore Central Hub",
        city="Coimbatore",
        mobile="+91 98422 11805",
        address="105 Cross Cut Road, Gandhipuram, Coimbatore 641012",
        status="Active",
    )
    hub_trichy = Hub(
        name="Trichy Bypass Hub",
        city="Trichy",
        mobile="+91 94430 77219",
        address="9 Thillai Nagar Main Rd, Trichy, TN 620018",
        status="Inactive",
    )
    db.add_all([hub_madurai, hub_cbe, hub_trichy])
    db.flush()

    # 4. Shops
    shop_murugan = Shop(
        code="SHP-SVK-01",
        name="Sri Murugan Crackers",
        owner_name="Balasubramanian T.",
        mobile="+91 98421 44510",
        address="14 Bypass Road, Sivakasi, TN 626123",
        area="Bypass Road",
        pickup_hours="09:00 AM – 09:00 PM",
        status="Verified",
        branch_id=mpt_office.id,
        manager_id=mgr_karthik.id,
    )
    shop_lakshmi = Shop(
        code="SHP-SVK-02",
        name="Lakshmi Fireworks Depot",
        owner_name="Sundararajan P.",
        mobile="+91 94431 22890",
        address="88 Sattur Main Road, Sivakasi, TN 626123",
        area="Sattur Rd",
        pickup_hours="09:30 AM – 08:30 PM",
        status="Verified",
        branch_id=mpt_office.id,
        manager_id=mgr_karthik.id,
    )
    shop_annamalai = Shop(
        code="SHP-SVK-03",
        name="Annamalai Sparklers",
        owner_name="Selvamani K.",
        mobile="+91 98400 77321",
        address="18 Main Road, Sivakasi, TN 626123",
        area="Main Rd",
        pickup_hours="09:00 AM – 08:00 PM",
        status="Verified",
        branch_id=per_office.id,
        manager_id=mgr_suresh.id,
    )
    shop_kaveri = Shop(
        code="SHP-SVK-04",
        name="Kaveri Agencies",
        owner_name="Murugesan R.",
        mobile="+91 94425 11980",
        address="22 Main Road, Sivakasi, TN 626123",
        area="Town Center",
        pickup_hours="08:30 AM – 07:30 PM",
        status="Verified",
        branch_id=spt_office.id,
        manager_id=mgr_manikandan.id,
    )
    db.add_all([shop_murugan, shop_lakshmi, shop_annamalai, shop_kaveri])
    db.flush()

    # 5. Pricing & Message Config
    pricing = PricingConfig(
        product_types="Crackers Box, Sparklers Carton, Gift Box",
        small_rate=40.0,
        medium_rate=55.0,
        large_rate=75.0,
        handling_charge=30.0,
        max_weight_kg=50.0,
        min_charge=50.0,
        max_dimensions_cm="120 × 90 × 90",
    )
    msg_cfg = MessageConfig(
        manager_id=mgr_karthik.id,
        template_name="Template A",
        send_to_shopkeeper_and_receiver=True,
        trigger_order_placed=True,
        trigger_parcel_packed=True,
        trigger_dispatched=True,
        trigger_in_transit=True,
        trigger_reached_destination=True,
        trigger_delivered=True,
        template_body=(
            "Peramman Parcel {TRACKING_ID} from {SHOP_NAME} ({SENDER_NAME}) "
            "to {RECEIVER_NAME} at {DESTINATION} is now {PARCEL_STATUS}"
        ),
    )
    db.add_all([pricing, msg_cfg])

    # 6. Parcels & Events
    parcels_seed = [
        {
            "parcel_code": "PRC-8801",
            "tracking_id": "#SVK_MPT_000001",
            "entry_type": "Office Entry",
            "branch_id": mpt_office.id,
            "shop_id": shop_murugan.id,
            "manager_id": mgr_karthik.id,
            "collector_id": col_aravind.id,
            "sender_name": "Ravi Kumar",
            "sender_mobile": "+91 98765 43210",
            "sender_address": "14 Bypass Rd, Sivakasi, TN 626123",
            "receiver_name": "Arun Kumar",
            "receiver_mobile": "+91 87654 32109",
            "destination_hub_id": hub_madurai.id,
            "destination_label": "Madurai Point Hub",
            "destination_address": "42 West Masi Street, Madurai",
            "product_type": "Crackers Box",
            "product_description": "Festival Assorted Pack",
            "quantity": 1,
            "weight_kg": 0.5,
            "length_cm": 10,
            "width_cm": 10,
            "height_cm": 10,
            "category": "Medium",
            "rate_per_kg": 55.0,
            "base_charge": 50.0,
            "additional_charge": 0.0,
            "total_charge": 50.0,
            "status": "Delivered",
            "hours_ago": 8,
            "delivered": True,
        },
        {
            "parcel_code": "PRC-8841",
            "tracking_id": "#SVK_SPT_000105",
            "entry_type": "Office Entry",
            "branch_id": mpt_office.id,
            "shop_id": shop_murugan.id,
            "manager_id": mgr_karthik.id,
            "collector_id": col_aravind.id,
            "sender_name": "Sri Murugan Crackers",
            "sender_mobile": "+91 98421 44510",
            "sender_address": "14 Bypass Rd, Sivakasi, TN 626123",
            "receiver_name": "Arun Kumar",
            "receiver_mobile": "+91 87654 32109",
            "destination_hub_id": hub_madurai.id,
            "destination_label": "Madurai Point Hub",
            "destination_address": "42 West Masi Street, Madurai",
            "product_type": "Crackers Box",
            "product_description": "Festival Assorted Pack",
            "quantity": 2,
            "weight_kg": 4.0,
            "length_cm": 20,
            "width_cm": 20,
            "height_cm": 15,
            "category": "Medium",
            "rate_per_kg": 55.0,
            "base_charge": 220.0,
            "additional_charge": 30.0,
            "total_charge": 250.0,
            "status": "Assigned",
            "hours_ago": 2,
            "delivered": False,
        },
        {
            "parcel_code": "PRC-8842",
            "tracking_id": "#SVK_SPT_000104",
            "entry_type": "Shop Entry",
            "branch_id": spt_office.id,
            "shop_id": shop_murugan.id,
            "manager_id": mgr_karthik.id,
            "collector_id": col_aravind.id,
            "sender_name": "Sri Murugan Crackers",
            "sender_mobile": "+91 98421 44510",
            "sender_address": "14 Bypass Rd, Sivakasi, TN 626123",
            "receiver_name": "Deepak V.",
            "receiver_mobile": "+91 98401 33410",
            "destination_hub_id": None,
            "destination_label": "Chennai Direct",
            "destination_address": "18 Usman Road, T. Nagar, Chennai",
            "product_type": "Sparklers Carton",
            "product_description": "Standard Sparklers Box",
            "quantity": 1,
            "weight_kg": 2.0,
            "length_cm": 15,
            "width_cm": 15,
            "height_cm": 10,
            "category": "Small",
            "rate_per_kg": 40.0,
            "base_charge": 80.0,
            "additional_charge": 0.0,
            "total_charge": 80.0,
            "status": "Packed",
            "hours_ago": 4,
            "delivered": False,
        },
        {
            "parcel_code": "PRC-8843",
            "tracking_id": "#SVK_SPT_000102",
            "entry_type": "Shop Entry",
            "branch_id": mpt_office.id,
            "shop_id": shop_lakshmi.id,
            "manager_id": mgr_karthik.id,
            "collector_id": col_aravind.id,
            "sender_name": "Lakshmi Fireworks Depot",
            "sender_mobile": "+91 94431 22890",
            "sender_address": "88 Sattur Rd, Sivakasi",
            "receiver_name": "Senthil Nathan",
            "receiver_mobile": "+91 98422 11805",
            "destination_hub_id": hub_cbe.id,
            "destination_label": "Coimbatore Central Hub",
            "destination_address": "105 Cross Cut Road, Coimbatore",
            "product_type": "Gift Box",
            "product_description": "Family Deluxe Gift Pack",
            "quantity": 4,
            "weight_kg": 12.0,
            "length_cm": 40,
            "width_cm": 30,
            "height_cm": 25,
            "category": "Large",
            "rate_per_kg": 75.0,
            "base_charge": 900.0,
            "additional_charge": 0.0,
            "total_charge": 900.0,
            "status": "In Transit",
            "hours_ago": 5,
            "delivered": False,
        },
        {
            "parcel_code": "PRC-8844",
            "tracking_id": "#M01_SMC_000105",
            "entry_type": "Shop Entry",
            "branch_id": mpt_office.id,
            "shop_id": shop_murugan.id,
            "manager_id": mgr_karthik.id,
            "collector_id": col_aravind.id,
            "sender_name": "Sri Murugan Crackers",
            "sender_mobile": "+91 98421 44510",
            "sender_address": "14 Bypass Rd, Sivakasi",
            "receiver_name": "Arun Kumar",
            "receiver_mobile": "+91 87654 32109",
            "destination_hub_id": hub_madurai.id,
            "destination_label": "Madurai Point Hub",
            "destination_address": "42 West Masi Street, Madurai",
            "product_type": "Crackers Box",
            "product_description": "Bulk Festive Cartons",
            "quantity": 6,
            "weight_kg": 42.0,
            "length_cm": 60,
            "width_cm": 40,
            "height_cm": 35,
            "category": "Large",
            "rate_per_kg": 75.0,
            "base_charge": 3150.0,
            "additional_charge": 0.0,
            "total_charge": 3150.0,
            "status": "Pending",
            "hours_ago": 1,
            "delivered": False,
        },
        {
            "parcel_code": "PRC-8845",
            "tracking_id": "#SVK_PER_000001",
            "entry_type": "Office Entry",
            "branch_id": per_office.id,
            "shop_id": shop_annamalai.id,
            "manager_id": mgr_suresh.id,
            "collector_id": col_kumar.id,
            "sender_name": "Annamalai Sparklers",
            "sender_mobile": "+91 98400 77321",
            "sender_address": "18 Main Road, Sivakasi",
            "receiver_name": "Murugesan R.",
            "receiver_mobile": "+91 94442 67890",
            "destination_hub_id": hub_trichy.id,
            "destination_label": "Trichy Bypass Hub",
            "destination_address": "9 Thillai Nagar Main Rd, Trichy",
            "product_type": "Crackers Box",
            "product_description": "Standard Box",
            "quantity": 2,
            "weight_kg": 6.0,
            "length_cm": 25,
            "width_cm": 20,
            "height_cm": 15,
            "category": "Medium",
            "rate_per_kg": 55.0,
            "base_charge": 330.0,
            "additional_charge": 0.0,
            "total_charge": 330.0,
            "status": "Dispatched",
            "hours_ago": 16,
            "delivered": False,
        },
        {
            "parcel_code": "PRC-8846",
            "tracking_id": "#SVK_SPT_000099",
            "entry_type": "Shop Entry",
            "branch_id": spt_office.id,
            "shop_id": shop_kaveri.id,
            "manager_id": mgr_manikandan.id,
            "collector_id": col_vignesh.id,
            "sender_name": "Kaveri Agencies",
            "sender_mobile": "+91 94425 11980",
            "sender_address": "22 Main Rd, Sivakasi",
            "receiver_name": "Arun Kumar",
            "receiver_mobile": "+91 87654 32109",
            "destination_hub_id": hub_madurai.id,
            "destination_label": "Madurai Point Hub",
            "destination_address": "42 West Masi Street, Madurai",
            "product_type": "Crackers Box",
            "product_description": "Festive Pack",
            "quantity": 3,
            "weight_kg": 6.0,
            "length_cm": 25,
            "width_cm": 20,
            "height_cm": 20,
            "category": "Medium",
            "rate_per_kg": 55.0,
            "base_charge": 330.0,
            "additional_charge": 0.0,
            "total_charge": 330.0,
            "status": "Delivered",
            "hours_ago": 24,
            "delivered": True,
        },
    ]

    for item in parcels_seed:
        created_ts = now - timedelta(hours=item["hours_ago"])
        p = Parcel(
            parcel_code=item["parcel_code"],
            tracking_id=item["tracking_id"],
            entry_type=item["entry_type"],
            branch_id=item["branch_id"],
            shop_id=item["shop_id"],
            manager_id=item["manager_id"],
            collector_id=item["collector_id"],
            sender_name=item["sender_name"],
            sender_mobile=item["sender_mobile"],
            sender_address=item["sender_address"],
            receiver_name=item["receiver_name"],
            receiver_mobile=item["receiver_mobile"],
            destination_hub_id=item["destination_hub_id"],
            destination_label=item["destination_label"],
            destination_address=item["destination_address"],
            product_type=item["product_type"],
            product_description=item["product_description"],
            quantity=item["quantity"],
            weight_kg=item["weight_kg"],
            length_cm=item["length_cm"],
            width_cm=item["width_cm"],
            height_cm=item["height_cm"],
            category=item["category"],
            rate_per_kg=item["rate_per_kg"],
            base_charge=item["base_charge"],
            additional_charge=item["additional_charge"],
            total_charge=item["total_charge"],
            status=item["status"],
            qr_payload=f"PERAMMAN:{item['tracking_id']}:{item['parcel_code']}",
            qr_ready=True,
            assigned_at=created_ts + timedelta(minutes=5),
            delivered_at=(created_ts + timedelta(hours=6)) if item["delivered"] else None,
            created_at=created_ts,
        )
        db.add(p)
        db.flush()

        if item["delivered"]:
            timeline = [
                ("ORDER PLACED", "Order Placed", "Sivakasi Branch", "Karthik R.", 0),
                ("PARCEL PACKED", "Packed", "Sivakasi Branch", "Karthik R.", 15),
                ("DISPATCHED (QR Scanned)", "Dispatched", "Sivakasi Collection Point", "Aravind S.", 75),
                ("IN TRANSIT", "In Transit", "NH-44 Highway Corridor", "Aravind S.", 230),
                ("REACHED DESTINATION HUB", "Reached Destination", item["destination_label"], "Aravind S.", 345),
                ("OUT FOR DELIVERY", "Out for Delivery", item["destination_label"], "Aravind S.", 405),
                ("DELIVERED / COMPLETED", "Delivered", item["destination_address"], "Aravind S.", 480),
            ]
        else:
            timeline = [
                ("ORDER PLACED", "Order Placed", "Sivakasi Branch", "Karthik R.", 0),
            ]
            if item["status"] in ("Packed", "Dispatched", "In Transit"):
                timeline.append(("PARCEL PACKED", "Packed", "Sivakasi Branch", "Karthik R.", 15))
            if item["status"] in ("Dispatched", "In Transit"):
                timeline.append(("DISPATCHED (QR Scanned)", "Dispatched", "Sivakasi Collection Point", "Aravind S.", 45))
            if item["status"] == "In Transit":
                timeline.append(("IN TRANSIT", "In Transit", "Highway Transit Hub", "Aravind S.", 110))

        for stage_title, st, loc, who, mins in timeline:
            db.add(
                ParcelEvent(
                    parcel_id=p.id,
                    stage_title=stage_title,
                    status=st,
                    location=loc,
                    scanned_by_name=who,
                    created_at=created_ts + timedelta(minutes=mins),
                )
            )

    # 7. Notifications
    db.add_all(
        [
            Notification(
                role="admin",
                kind="parcel_new",
                title="New parcel registered",
                subtitle="#SVK_MPT_000001",
                parcel_tracking_id="#SVK_MPT_000001",
                created_at=now - timedelta(minutes=30),
            ),
            Notification(
                role="admin",
                kind="parcel_dispatched",
                title="Parcel dispatched",
                subtitle="#SVK_MPT_000001",
                parcel_tracking_id="#SVK_MPT_000001",
                created_at=now - timedelta(minutes=65),
            ),
            Notification(
                role="admin",
                kind="sms_sent",
                title="Customer message sent",
                subtitle="#SVK_MPT_000001",
                parcel_tracking_id="#SVK_MPT_000001",
                created_at=now - timedelta(minutes=95),
            ),
            Notification(
                role="admin",
                kind="maintenance",
                title="System maintenance",
                subtitle="Scheduled on 05 Nov 2026",
                created_at=now - timedelta(days=1),
            ),
            Notification(
                user_id=mgr_karthik.id,
                role="manager",
                kind="parcel_new",
                title="Order placed & QR ready",
                subtitle="#SVK_MPT_000001 • Sri Murugan Crackers",
                parcel_tracking_id="#SVK_MPT_000001",
                created_at=now - timedelta(minutes=25),
            ),
            Notification(
                user_id=mgr_karthik.id,
                role="manager",
                kind="parcel_dispatched",
                title="Collector dispatched parcel",
                subtitle="Aravind S. scanned #SVK_MPT_000001",
                parcel_tracking_id="#SVK_MPT_000001",
                created_at=now - timedelta(minutes=60),
            ),
            Notification(
                user_id=mgr_karthik.id,
                role="manager",
                kind="sms_sent",
                title="SMS & WhatsApp sent",
                subtitle="Template A delivered to Arun Kumar",
                parcel_tracking_id="#SVK_MPT_000001",
                created_at=now - timedelta(minutes=90),
            ),
            Notification(
                user_id=mgr_karthik.id,
                role="manager",
                kind="shop_assigned",
                title="New shop assigned by Admin",
                subtitle="Lakshmi Fireworks Depot mapped to MPT OFFICE",
                created_at=now - timedelta(days=1),
            ),
            Notification(
                user_id=col_aravind.id,
                role="collector",
                kind="parcel_new",
                title="New order assigned",
                subtitle="#SVK_SPT_000105 • Sri Murugan Crackers",
                parcel_tracking_id="#SVK_SPT_000105",
                created_at=now - timedelta(minutes=20),
            ),
        ]
    )

    db.commit()

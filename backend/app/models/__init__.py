from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Branch(Base):
    __tablename__ = "branches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), default="Active", nullable=False)
    mobile: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[str] = mapped_column(String(120), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    pincode: Mapped[str] = mapped_column(String(20), nullable=False)
    timings: Mapped[str] = mapped_column(String(60), default="08:00 AM – 09:00 PM", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    users: Mapped[list["User"]] = relationship("User", back_populates="branch")
    shops: Mapped[list["Shop"]] = relationship("Shop", back_populates="branch")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    login_id: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # admin | manager | collector
    status: Mapped[str] = mapped_column(String(20), default="Active", nullable=False)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id", ondelete="SET NULL"), nullable=True)
    parent_manager_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    hq_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    branch: Mapped[Branch | None] = relationship("Branch", back_populates="users")
    parent_manager: Mapped["User | None"] = relationship("User", remote_side=[id], foreign_keys=[parent_manager_id])


class Hub(Base):
    __tablename__ = "hubs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    mobile: Mapped[str] = mapped_column(String(30), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="Active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Shop(Base):
    __tablename__ = "shops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    owner_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    mobile: Mapped[str] = mapped_column(String(30), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    area: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    pickup_hours: Mapped[str] = mapped_column(String(60), default="09:00 AM – 08:00 PM", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="Verified", nullable=False)
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id", ondelete="SET NULL"), nullable=True)
    manager_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    branch: Mapped[Branch | None] = relationship("Branch", back_populates="shops")


class PricingConfig(Base):
    __tablename__ = "pricing_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_types: Mapped[str] = mapped_column(String(300), default="Sparklers Carton, Gift Box", nullable=False)
    small_rate: Mapped[float] = mapped_column(Float, default=40.0, nullable=False)
    medium_rate: Mapped[float] = mapped_column(Float, default=55.0, nullable=False)
    large_rate: Mapped[float] = mapped_column(Float, default=75.0, nullable=False)
    handling_charge: Mapped[float] = mapped_column(Float, default=30.0, nullable=False)
    max_weight_kg: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)
    min_charge: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)
    max_dimensions_cm: Mapped[str] = mapped_column(String(60), default="120 × 90 × 90", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class MessageConfig(Base):
    __tablename__ = "message_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    manager_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    template_name: Mapped[str] = mapped_column(String(80), default="Template A", nullable=False)
    send_to_shopkeeper_and_receiver: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trigger_order_placed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trigger_parcel_packed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trigger_dispatched: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trigger_in_transit: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trigger_reached_destination: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trigger_delivered: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    template_body: Mapped[str] = mapped_column(
        Text,
        default=(
            "Peramman Parcel {TRACKING_ID} from {SHOP_NAME} ({SENDER_NAME}) "
            "to {RECEIVER_NAME} at {DESTINATION} is now {PARCEL_STATUS}."
        ),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Parcel(Base):
    __tablename__ = "parcels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    parcel_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    tracking_id: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    entry_type: Mapped[str] = mapped_column(String(40), default="Office Entry", nullable=False)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id", ondelete="CASCADE"), nullable=False)
    shop_id: Mapped[int | None] = mapped_column(ForeignKey("shops.id", ondelete="SET NULL"), nullable=True)
    manager_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    collector_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    sender_name: Mapped[str] = mapped_column(String(120), nullable=False)
    sender_mobile: Mapped[str] = mapped_column(String(30), nullable=False)
    sender_address: Mapped[str] = mapped_column(Text, nullable=False)

    receiver_name: Mapped[str] = mapped_column(String(120), nullable=False)
    receiver_mobile: Mapped[str] = mapped_column(String(30), nullable=False)
    destination_type: Mapped[str] = mapped_column(String(80), default="Outside Chennai (Select Hub)", nullable=False)
    destination_hub_id: Mapped[int | None] = mapped_column(ForeignKey("hubs.id", ondelete="SET NULL"), nullable=True)
    destination_label: Mapped[str] = mapped_column(String(140), nullable=False)
    destination_address: Mapped[str] = mapped_column(Text, default="", nullable=False)

    product_type: Mapped[str] = mapped_column(String(80), nullable=False)
    product_description: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    weight_kg: Mapped[float] = mapped_column(Float, nullable=False)
    length_cm: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    width_cm: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    height_cm: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    category: Mapped[str] = mapped_column(String(20), default="Medium", nullable=False)

    rate_per_kg: Mapped[float] = mapped_column(Float, default=55.0, nullable=False)
    base_charge: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    additional_charge: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_charge: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    status: Mapped[str] = mapped_column(String(40), default="Order Placed", nullable=False, index=True)
    qr_payload: Mapped[str] = mapped_column(String(200), nullable=False)
    qr_ready: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    events: Mapped[list["ParcelEvent"]] = relationship(
        "ParcelEvent", back_populates="parcel", cascade="all, delete-orphan", order_by="ParcelEvent.created_at.desc()"
    )


class ParcelEvent(Base):
    __tablename__ = "parcel_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    parcel_id: Mapped[int] = mapped_column(ForeignKey("parcels.id", ondelete="CASCADE"), nullable=False, index=True)
    stage_title: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    location: Mapped[str] = mapped_column(String(140), default="", nullable=False)
    scanned_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    scanned_by_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    parcel: Mapped[Parcel] = relationship("Parcel", back_populates="events")


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(40), default="parcel_new", nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    subtitle: Mapped[str] = mapped_column(String(240), nullable=False)
    parcel_tracking_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class NotificationLog(Base):
    __tablename__ = "notification_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    parcel_id: Mapped[int] = mapped_column(ForeignKey("parcels.id", ondelete="CASCADE"), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)  # SMS | WhatsApp
    recipient_type: Mapped[str] = mapped_column(String(30), nullable=False)  # Shopkeeper | Receiver
    recipient_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    message_body: Mapped[str] = mapped_column(Text, nullable=False)
    provider_status: Mapped[str] = mapped_column(String(30), default="Pending Approval", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PasswordResetOtp(Base):
    __tablename__ = "password_reset_otps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    otp_code: Mapped[str] = mapped_column(String(10), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

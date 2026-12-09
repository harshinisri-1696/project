from datetime import datetime
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    identifier: str = Field(..., examples=["admin@peramman.com", "M01_karthik", "aravind_col"])
    password: str = Field(..., min_length=1)
    role: str = Field(..., pattern="^(admin|manager|collector)$")
    remember_me: bool = True


class UserOut(BaseModel):
    id: int
    login_id: str
    email: str | None = None
    phone: str
    full_name: str
    role: str
    status: str
    branch_id: int | None = None
    branch_name: str | None = None
    branch_code: str | None = None
    parent_manager_id: int | None = None
    parent_manager_name: str | None = None
    hq_name: str | None = None
    last_login_at: datetime | None = None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ForgotPasswordRequest(BaseModel):
    identifier: str
    role: str = Field(..., pattern="^(admin|manager|collector)$")


class ForgotPasswordResponse(BaseModel):
    message: str
    demo_otp: str | None = None


class ResetPasswordRequest(BaseModel):
    identifier: str
    role: str = Field(..., pattern="^(admin|manager|collector)$")
    otp_code: str = Field(..., min_length=6, max_length=6)
    new_password: str = Field(..., min_length=8)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None


class BranchBase(BaseModel):
    name: str
    code: str
    status: str = "Active"
    mobile: str
    email: str
    address: str
    city: str
    pincode: str
    timings: str = "08:00 AM – 09:00 PM"


class BranchCreate(BranchBase):
    pass


class BranchOut(BranchBase):
    id: int
    managers_count: int = 0
    collectors_count: int = 0
    shops_count: int = 0


class HubBase(BaseModel):
    name: str
    city: str
    mobile: str
    address: str
    status: str = "Active"


class HubCreate(HubBase):
    pass


class HubOut(HubBase):
    id: int


class ShopBase(BaseModel):
    name: str
    code: str | None = None
    owner_name: str = ""
    mobile: str
    address: str
    area: str = ""
    pickup_hours: str = "09:00 AM – 08:00 PM"
    status: str = "Verified"
    branch_id: int | None = None
    manager_id: int | None = None


class ShopCreate(ShopBase):
    pass


class ShopOut(ShopBase):
    id: int
    branch_name: str | None = None
    branch_code: str | None = None
    manager_name: str | None = None


class AssignShopsRequest(BaseModel):
    shop_ids: list[int]
    manager_id: int | None = None


class ManagerCreate(BaseModel):
    full_name: str
    phone: str
    login_id: str
    email: str | None = None
    password: str = Field(..., min_length=4)
    branch_id: int | None = None
    shop_id: int | None = None
    status: str = "Active"


class ManagerUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    login_id: str | None = None
    email: str | None = None
    password: str | None = None
    branch_id: int | None = None
    shop_id: int | None = None
    status: str | None = None


class CollectorCreate(BaseModel):
    full_name: str
    phone: str
    login_id: str
    email: str | None = None
    password: str = Field(..., min_length=4)
    branch_id: int | None = None
    parent_manager_id: int | None = None
    status: str = "Active"


class CollectorUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    login_id: str | None = None
    email: str | None = None
    password: str | None = None
    branch_id: int | None = None
    parent_manager_id: int | None = None
    status: str | None = None


class PricingConfigOut(BaseModel):
    product_types: str
    small_rate: float
    medium_rate: float
    large_rate: float
    handling_charge: float
    max_weight_kg: float
    min_charge: float
    max_dimensions_cm: str


class PricingConfigUpdate(PricingConfigOut):
    pass


class MessageConfigOut(BaseModel):
    manager_id: int | None = None
    template_name: str
    send_to_shopkeeper_and_receiver: bool
    trigger_order_placed: bool
    trigger_parcel_packed: bool
    trigger_dispatched: bool
    trigger_in_transit: bool
    trigger_reached_destination: bool
    trigger_delivered: bool
    template_body: str


class MessageConfigUpdate(MessageConfigOut):
    pass


class ChargeCalculationRequest(BaseModel):
    weight_kg: float = Field(..., gt=0)
    length_cm: int = Field(..., gt=0)
    width_cm: int = Field(..., gt=0)
    height_cm: int = Field(..., gt=0)
    category: str = Field(..., pattern="^(Small|Medium|Large)$")
    additional_charge: float = 0.0


class ChargeCalculationResponse(BaseModel):
    category: str
    rate_per_kg: float
    base_charge: float
    additional_charge: float
    total_charge: float
    within_limits: bool
    limit_message: str | None = None


class ParcelCreateRequest(BaseModel):
    entry_type: str = "Office Entry"
    shop_id: int | None = None
    collector_id: int | None = None
    sender_name: str
    sender_mobile: str
    sender_address: str
    receiver_name: str
    receiver_mobile: str
    destination_type: str = "Outside Chennai (Select Hub)"
    destination_hub_id: int | None = None
    destination_label: str
    destination_address: str = ""
    product_type: str
    product_description: str = ""
    quantity: int = Field(1, ge=1)
    weight_kg: float = Field(..., gt=0)
    length_cm: int = Field(10, ge=1)
    width_cm: int = Field(10, ge=1)
    height_cm: int = Field(10, ge=1)
    category: str = Field("Medium", pattern="^(Small|Medium|Large)$")
    additional_charge: float = 0.0


class ParcelEventOut(BaseModel):
    id: int
    stage_title: str
    status: str
    location: str
    scanned_by_name: str
    notes: str
    created_at: datetime


class ParcelOut(BaseModel):
    id: int
    parcel_code: str
    tracking_id: str
    entry_type: str
    branch_id: int
    branch_name: str
    shop_id: int | None = None
    shop_name: str | None = None
    manager_id: int
    manager_name: str
    collector_id: int | None = None
    collector_name: str | None = None
    collector_phone: str | None = None
    sender_name: str
    sender_mobile: str
    sender_address: str
    receiver_name: str
    receiver_mobile: str
    destination_type: str
    destination_hub_id: int | None = None
    destination_label: str
    destination_address: str
    product_type: str
    product_description: str
    quantity: int
    weight_kg: float
    length_cm: int
    width_cm: int
    height_cm: int
    category: str
    rate_per_kg: float
    base_charge: float
    additional_charge: float
    total_charge: float
    status: str
    qr_payload: str
    qr_ready: bool
    assigned_at: datetime | None = None
    delivered_at: datetime | None = None
    created_at: datetime
    events: list[ParcelEventOut] = []


class QrScanRequest(BaseModel):
    qr_or_tracking_id: str


class UpdateParcelStageRequest(BaseModel):
    next_status: str
    location: str
    notes: str = ""


class NotificationOut(BaseModel):
    id: int
    kind: str
    title: str
    subtitle: str
    parcel_tracking_id: str | None = None
    is_read: bool
    created_at: datetime


class NotificationLogOut(BaseModel):
    id: int
    parcel_id: int
    channel: str
    recipient_type: str
    recipient_phone: str
    message_body: str
    provider_status: str
    created_at: datetime

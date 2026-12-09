from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import MessageConfig, Notification, NotificationLog, Parcel, Shop


STATUS_TRIGGER_MAP = {
    "Order Placed": "trigger_order_placed",
    "Packed": "trigger_parcel_packed",
    "Dispatched": "trigger_dispatched",
    "In Transit": "trigger_in_transit",
    "Reached Destination": "trigger_reached_destination",
    "Delivered": "trigger_delivered",
}


def render_parcel_message(template_body: str, parcel: Parcel, shop_name: str) -> str:
    return (
        template_body.replace("{TRACKING_ID}", parcel.tracking_id)
        .replace("{SHOP_NAME}", shop_name or parcel.sender_name)
        .replace("{SENDER_NAME}", parcel.sender_name)
        .replace("{RECEIVER_NAME}", parcel.receiver_name)
        .replace("{DESTINATION}", parcel.destination_label)
        .replace("{PARCEL_STATUS}", parcel.status)
    )


def dispatch_parcel_notifications(
    db: Session,
    parcel: Parcel,
    event_status: str,
) -> list[NotificationLog]:
    """
    Create SMS & WhatsApp notification logs according to Admin MessageConfig.
    Dispatches through the configured provider or queues for approval when
    MESSAGING_REQUIRE_APPROVAL is enabled.
    """
    config = (
        db.query(MessageConfig)
        .filter(MessageConfig.manager_id == parcel.manager_id)
        .first()
        or db.query(MessageConfig).first()
    )
    if config is None:
        return []

    trigger_attr = STATUS_TRIGGER_MAP.get(event_status)
    if trigger_attr and not getattr(config, trigger_attr, True):
        return []

    shop_name = parcel.sender_name
    if parcel.shop_id:
        shop = db.get(Shop, parcel.shop_id)
        if shop:
            shop_name = shop.name

    rendered = render_parcel_message(config.template_body, parcel, shop_name)
    provider_status = (
        "Pending Approval"
        if settings.messaging_require_approval
        else ("Dispatched" if settings.messaging_provider_mode != "sandbox" else "Sandbox Sent")
    )

    recipients: list[tuple[str, str]] = [("Receiver", parcel.receiver_mobile)]
    if config.send_to_shopkeeper_and_receiver:
        recipients.append(("Shopkeeper", parcel.sender_mobile))

    logs: list[NotificationLog] = []
    for recipient_type, phone in recipients:
        for channel in ("SMS", "WhatsApp"):
            entry = NotificationLog(
                parcel_id=parcel.id,
                channel=channel,
                recipient_type=recipient_type,
                recipient_phone=phone,
                message_body=rendered,
                provider_status=provider_status,
            )
            db.add(entry)
            logs.append(entry)

    db.add(
        Notification(
            user_id=parcel.manager_id,
            role="manager",
            kind="sms_sent",
            title="SMS & WhatsApp sent" if not settings.messaging_require_approval else "SMS & WhatsApp queued",
            subtitle=f"{config.template_name} for {parcel.receiver_name} ({parcel.tracking_id})",
            parcel_tracking_id=parcel.tracking_id,
        )
    )
    db.add(
        Notification(
            user_id=None,
            role="admin",
            kind="sms_sent",
            title="Customer message sent" if not settings.messaging_require_approval else "Customer message queued",
            subtitle=parcel.tracking_id,
            parcel_tracking_id=parcel.tracking_id,
        )
    )
    return logs

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from catalog.models import Product

from .models import Order, Payment

S = Order.Status

ALLOWED_TRANSITIONS = {
    S.PENDING: {S.CONFIRMED, S.CANCELLED},
    S.CONFIRMED: {S.PROCESSING, S.SHIPPED, S.CANCELLED},
    S.PROCESSING: {S.SHIPPED, S.CANCELLED},
    S.SHIPPED: {S.DELIVERED},
    S.DELIVERED: set(),
    S.CANCELLED: set(),
}

CUSTOMER_CAN_CANCEL = {S.PENDING, S.CONFIRMED}


def change_order_status(order_id, new_status, by_customer=False):
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        current = order.status

        if by_customer:
            if current not in CUSTOMER_CAN_CANCEL:
                raise ValidationError(
                    {"detail": f"This order cannot be cancelled because its status is {current}."}
                )
        elif new_status not in ALLOWED_TRANSITIONS[current]:
            raise ValidationError(
                {"status": f"Cannot change status from {current} to {new_status}."}
            )

        if new_status == S.CANCELLED:
            for item in order.items.all():
                if item.product_id:  # product may have been deleted
                    Product.objects.filter(pk=item.product_id).update(
                        stock=F("stock") + item.quantity,
                        updated_at=timezone.now(),
                    )
            Payment.objects.filter(order=order).update(
                status=Payment.Status.CANCELLED, updated_at=timezone.now()
            )
        elif new_status == S.DELIVERED:
            Payment.objects.filter(order=order).update(
                status=Payment.Status.PAID, updated_at=timezone.now()
            )

        order.status = new_status
        order.save(update_fields=["status", "updated_at"])
    return order
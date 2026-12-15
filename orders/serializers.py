import re

from rest_framework import serializers

from .models import Address
from decimal import Decimal

from django.db import transaction

from cart.models import CartItem
from catalog.models import Product
from .models import Address, Order, OrderItem, Payment


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = [
            "id", "full_name", "phone", "line1", "line2",
            "city", "state", "postal_code", "country", "created_at",
        ]
        read_only_fields = ["created_at"]

    def validate_phone(self, value):
        if not re.fullmatch(r"\+?\d{10,15}", value):
            raise serializers.ValidationError(
                "Enter a valid phone number (10-15 digits, optional leading +)."
            )
        return value

    def validate_postal_code(self, value):
        if not re.fullmatch(r"[A-Za-z0-9 -]{4,10}", value):
            raise serializers.ValidationError(
                "Enter a valid postal code (4-10 letters, digits, spaces or dashes)."
            )
        return value
    
class PlaceOrderSerializer(serializers.Serializer):
    """INPUT: what the customer sends when placing an order."""
    product_name = serializers.CharField(required=False)
    quantity = serializers.IntegerField(min_value=1, default=1)
    address = serializers.IntegerField(min_value=1, required=False)

    def validate_address(self, value):
        try:
            return Address.objects.get(pk=value, user=self.context["request"].user)
        except Address.DoesNotExist:
            raise serializers.ValidationError("Address not found.")

    def validate(self, attrs):
        if "address" not in attrs:
            latest = self.context["request"].user.addresses.first()
            if latest is None:
                raise serializers.ValidationError(
                    {"address": "You have no saved address. Add one at /api/addresses/ first."}
                )
            attrs["address"] = latest
        return attrs

    def create(self, validated_data):
        user = self.context["request"].user
        address = validated_data["address"]
        name = validated_data.get("product_name")
        quantity = validated_data["quantity"]

        with transaction.atomic():
            # 1. Work out WHAT is being bought: {product_id: quantity}
            if name:
                product = Product.objects.filter(name__iexact=name, is_active=True).first()
                if product is None:
                    raise serializers.ValidationError(
                        {"product_name": f'No product named "{name}".'}
                    )
                wanted = {product.pk: quantity}
            else:
                wanted = {
                    item.product_id: item.quantity
                    for item in CartItem.objects.filter(cart__user=user)
                }
                if not wanted:
                    raise serializers.ValidationError(
                        {"detail": "Your cart is empty. Send product_name to order a product directly."}
                    )

            # 2. Lock those products and re-check stock
            products = (
                Product.objects.select_for_update()
                .filter(pk__in=wanted.keys())
                .order_by("pk")
            )
            errors, lines, total = [], [], Decimal("0.00")
            for product in products:
                qty = wanted[product.pk]
                if not product.is_active:
                    errors.append(f'"{product.name}" is no longer available.')
                elif product.stock < qty:
                    errors.append(
                        f'"{product.name}": only {product.stock} in stock, you asked for {qty}.'
                    )
                else:
                    lines.append((product, qty))
                    total += product.price * qty
            if errors:
                raise serializers.ValidationError({"detail": errors})

            # 3. Create the order with a COPY of the address
            order = Order.objects.create(
                user=user,
                total_amount=total,
                ship_full_name=address.full_name,
                ship_phone=address.phone,
                ship_line1=address.line1,
                ship_line2=address.line2,
                ship_city=address.city,
                ship_state=address.state,
                ship_postal_code=address.postal_code,
                ship_country=address.country,
            )

            # 4. Items, stock reduction
            for product, qty in lines:
                OrderItem.objects.create(
                    order=order,
                    product=product,
                    product_name=product.name,
                    unit_price=product.price,
                    quantity=qty,
                )
                product.stock -= qty
                product.save(update_fields=["stock", "updated_at"])

            # 5. Payment record (COD, pending)
            Payment.objects.create(
                order=order, method=order.payment_method, amount=total
            )

            # 6. Remove the ordered products from the cart
            CartItem.objects.filter(
                cart__user=user, product_id__in=wanted.keys()
            ).delete()

        return order


class OrderItemSerializer(serializers.ModelSerializer):
    """OUTPUT: one line of an order."""
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = ["id", "product_name", "unit_price", "quantity", "subtotal"]


class OrderSerializer(serializers.ModelSerializer):
    """OUTPUT: the full order details (address and price included)."""
    items = OrderItemSerializer(many=True, read_only=True)
    payment_status = serializers.CharField(source="payment.status", read_only=True)
    delivery_address = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id", "status", "payment_method", "payment_status",
            "total_amount", "delivery_address", "items", "created_at",
        ]

    def get_delivery_address(self, obj):
        return {
            "full_name": obj.ship_full_name,
            "phone": obj.ship_phone,
            "line1": obj.ship_line1,
            "line2": obj.ship_line2,
            "city": obj.ship_city,
            "state": obj.ship_state,
            "postal_code": obj.ship_postal_code,
            "country": obj.ship_country,
        }
        
        
class AdminOrderSerializer(OrderSerializer):
    """OUTPUT for admins: same as OrderSerializer plus who ordered."""
    customer = serializers.CharField(source="user.username", read_only=True)
    customer_email = serializers.CharField(source="user.email", read_only=True)

    class Meta(OrderSerializer.Meta):
        fields = OrderSerializer.Meta.fields + ["customer", "customer_email"]


class OrderStatusSerializer(serializers.Serializer):
    """INPUT: the new status sent by the admin."""
    status = serializers.ChoiceField(choices=Order.Status.choices)
    
class PaymentSerializer(serializers.ModelSerializer):
    """OUTPUT: payment details for the customer."""
    order_id = serializers.IntegerField(read_only=True)
    order_status = serializers.CharField(source="order.status", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id", "order_id", "order_status",
            "method", "status", "amount",
            "created_at", "updated_at",
        ]


class AdminPaymentSerializer(PaymentSerializer):
    """OUTPUT for admins: same plus who paid."""
    customer = serializers.CharField(source="order.user.username", read_only=True)

    class Meta(PaymentSerializer.Meta):
        fields = PaymentSerializer.Meta.fields + ["customer"]
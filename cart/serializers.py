from rest_framework import serializers

from catalog.models import Product
from .models import Cart, CartItem

class ProductNameField(serializers.SlugRelatedField):
    """Accepts a product NAME and returns the matching Product object."""
    default_error_messages = {
        "does_not_exist": 'No product named "{value}".',
        "multiple": "More than one product has this name. "
                    "Ask the admin to make product names unique.",
    }

    def to_internal_value(self, data):
        matches = list(
            self.get_queryset().filter(name__iexact=str(data).strip())[:2]
        )
        if not matches:
            self.fail("does_not_exist", value=data)
        if len(matches) > 1:
            self.fail("multiple")
        return matches[0]


class CartItemSerializer(serializers.ModelSerializer):
    """How one cart line looks in the response."""
    product = serializers.IntegerField(source="product_id", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_image = serializers.ImageField(source="product.image", read_only=True)
    unit_price = serializers.DecimalField(
        source="product.price", max_digits=10, decimal_places=2, read_only=True
    )
    subtotal = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True
    )
    available = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = [
            "id", "product", "product_name", "product_image",
            "unit_price", "quantity", "subtotal", "available",
        ]

    def get_available(self, obj):
        p = obj.product
        return p.is_active and p.stock >= obj.quantity


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_items = serializers.IntegerField(read_only=True)
    total_amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True
    )

    class Meta:
        model = Cart
        fields = ["id", "items", "total_items", "total_amount"]


class AddToCartSerializer(serializers.Serializer):
    product_name = ProductNameField(
        slug_field="name",
        queryset=Product.objects.filter(is_active=True),
        source="product",
    )
    quantity = serializers.IntegerField(min_value=1, default=1)

    def validate(self, attrs):
        product = attrs["product"]
        quantity = attrs["quantity"]
        user = self.context["request"].user

        if product.stock == 0:
            raise serializers.ValidationError({"product_name": "This product is out of stock."})

        existing = CartItem.objects.filter(cart__user=user, product=product).first()
        already = existing.quantity if existing else 0

        if already + quantity > product.stock:
            raise serializers.ValidationError({
                "quantity": f"Only {product.stock} in stock. "
                            f"You already have {already} in your cart."
            })
        return attrs


class UpdateQuantitySerializer(serializers.Serializer):
    """Validates the body of PATCH /cart/items/<id>/."""
    quantity = serializers.IntegerField(min_value=1)

    def validate_quantity(self, value):
        product = self.context["item"].product
        if not product.is_active:
            raise serializers.ValidationError("This product is no longer available.")
        if value > product.stock:
            raise serializers.ValidationError(f"Only {product.stock} in stock.")
        return value
    
class RemoveFromCartSerializer(serializers.Serializer):
    """Finds one of the user's cart lines by product name."""
    product_name = ProductNameField(
        slug_field="name",
        queryset=Product.objects.all(),      # includes inactive products
        source="product",
    )

    def validate(self, attrs):
        user = self.context["request"].user
        item = (
            CartItem.objects.select_related("product")
            .filter(cart__user=user, product=attrs["product"])
            .first()
        )
        if item is None:
            raise serializers.ValidationError(
                {"product_name": "This product is not in your cart."}
            )
        attrs["item"] = item
        return attrs


class UpdateByNameSerializer(RemoveFromCartSerializer):
    quantity = serializers.IntegerField(min_value=1)

    def validate(self, attrs):
        attrs = super().validate(attrs)          # finds attrs["item"]
        product = attrs["product"]
        if not product.is_active:
            raise serializers.ValidationError(
                {"product_name": "This product is no longer available."}
            )
        if attrs["quantity"] > product.stock:
            raise serializers.ValidationError(
                {"quantity": f"Only {product.stock} in stock."}
            )
        return attrs
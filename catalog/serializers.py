from rest_framework import serializers

from .models import Category , Product


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "description"]

    def validate_name(self, value):
        value = value.strip()
        duplicates = Category.objects.filter(name__iexact=value)
        if self.instance:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError("A category with this name already exists.")
        return value
    
class ProductSerializer(serializers.ModelSerializer):
    """Used by ADMIN: full read/write."""
    category_name = serializers.CharField(source="category.name", read_only=True)
    in_stock = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id", "category", "category_name", "name", "description",
            "price", "stock", "image", "is_active", "in_stock",
            "created_at", "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def get_in_stock(self, obj):
        return obj.stock > 0

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name cannot be blank.")

        duplicates = Product.objects.filter(name__iexact=value)
        if self.instance:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError("A product with this name already exists.")
        return value 

    def validate_image(self, image):
        if image and image.size > 2 * 1024 * 1024:
            raise serializers.ValidationError("Image must be 2 MB or smaller.")
        return image


class ProductPublicSerializer(serializers.ModelSerializer):
    """Used by CUSTOMERS / public: read only, hides admin-only fields."""
    category_name = serializers.CharField(source="category.name", read_only=True)
    in_stock = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id", "category", "category_name", "name", "description",
            "price", "stock", "image", "in_stock",
        ]

    def get_in_stock(self, obj):
        return obj.stock > 0
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsCustomer
from .models import Cart, CartItem
from .serializers import (
    AddToCartSerializer,
    CartSerializer,
    RemoveFromCartSerializer,
    UpdateByNameSerializer,
    UpdateQuantitySerializer,
)


def get_cart(user):
    """Return the user's cart (created if missing) with items preloaded."""
    cart, _ = Cart.objects.get_or_create(user=user)
    return Cart.objects.prefetch_related(
        Prefetch("items", queryset=CartItem.objects.select_related("product").order_by("id"))
    ).get(pk=cart.pk)


def cart_response(request, http_status=status.HTTP_200_OK):
    data = CartSerializer(get_cart(request.user), context={"request": request}).data
    return Response(data, status=http_status)


class CartView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request):
        return cart_response(request)


class AddToCartView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request):
        serializer = AddToCartSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        product = serializer.validated_data["product"]
        quantity = serializer.validated_data["quantity"]

        cart, _ = Cart.objects.get_or_create(user=request.user)
        item, created = CartItem.objects.get_or_create(
            cart=cart, product=product, defaults={"quantity": quantity}
        )
        if not created:
            item.quantity += quantity
            item.save(update_fields=["quantity"])

        return cart_response(
            request,
            status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class CartItemView(APIView):
    permission_classes = [IsCustomer]

    def get_item(self, request, pk):
        # cart__user=request.user means you can only reach YOUR OWN items
        return get_object_or_404(
            CartItem.objects.select_related("product"),
            pk=pk,
            cart__user=request.user,
        )

    def patch(self, request, pk):
        item = self.get_item(request, pk)
        serializer = UpdateQuantitySerializer(
            data=request.data, context={"item": item}
        )
        serializer.is_valid(raise_exception=True)
        item.quantity = serializer.validated_data["quantity"]
        item.save(update_fields=["quantity"])
        return cart_response(request)

    def delete(self, request, pk):
        self.get_item(request, pk).delete()
        return cart_response(request)
    
class CartUpdateView(APIView):
    permission_classes = [IsCustomer]

    def patch(self, request):
        serializer = UpdateByNameSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        item = serializer.validated_data["item"]
        item.quantity = serializer.validated_data["quantity"]
        item.save(update_fields=["quantity"])
        return cart_response(request)


class CartRemoveView(APIView):
    permission_classes = [IsCustomer]

    def delete(self, request):
        serializer = RemoveFromCartSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.validated_data["item"].delete()
        return cart_response(request)
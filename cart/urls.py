from django.urls import path
from .views import (
    AddToCartView, CartItemView, CartRemoveView, CartUpdateView, CartView,
)

urlpatterns = [
    path("cart/", CartView.as_view(), name="cart"),
    path("cart/add/", AddToCartView.as_view(), name="cart-add"),
    path("cart/update/", CartUpdateView.as_view(), name="cart-update"),
    path("cart/remove/", CartRemoveView.as_view(), name="cart-remove"),
    path("cart/items/<int:pk>/", CartItemView.as_view(), name="cart-item"),
]
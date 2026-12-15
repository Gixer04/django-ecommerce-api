from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import (
    AddressViewSet,
    AdminOrderViewSet,
    AdminPaymentViewSet,
    OrderCancelView,
    OrderDetailView,
    OrderListCreateView,
    OrderPaymentView,
    PaymentListView,
)

router = SimpleRouter()
router.register("addresses", AddressViewSet, basename="address")
router.register("admin/orders", AdminOrderViewSet, basename="admin-order")
router.register("admin/payments", AdminPaymentViewSet, basename="admin-payment")

urlpatterns = router.urls + [
    path("orders/", OrderListCreateView.as_view(), name="order-list"),
    path("orders/<int:pk>/", OrderDetailView.as_view(), name="order-detail"),
    path("orders/<int:pk>/cancel/", OrderCancelView.as_view(), name="order-cancel"),
    path("orders/<int:pk>/payment/", OrderPaymentView.as_view(), name="order-payment"),
    path("payments/", PaymentListView.as_view(), name="payment-list"),
]
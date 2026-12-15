from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics, viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole, IsCustomer


from .models import Address, Order, Payment
from .serializers import (
    AddressSerializer,
    AdminOrderSerializer,
    AdminPaymentSerializer,
    OrderSerializer,
    OrderStatusSerializer,
    PaymentSerializer,
    PlaceOrderSerializer,
)
from .services import change_order_status

class AddressViewSet(viewsets.ModelViewSet):
    serializer_class = AddressSerializer
    permission_classes = [IsCustomer]

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


def orders_of(user):
    return (
        Order.objects.filter(user=user)
        .select_related("payment")
        .prefetch_related("items")
    )


class OrderListCreateView(generics.ListCreateAPIView):
    """POST = place an order, GET = my orders (newest first)."""
    permission_classes = [IsCustomer]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return orders_of(self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = PlaceOrderSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        order = serializer.save()
        return Response(OrderSerializer(order).data, status=201)


class OrderDetailView(generics.RetrieveAPIView):
    """GET one of my orders."""
    permission_classes = [IsCustomer]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return orders_of(self.request.user)
    
    
class OrderCancelView(APIView):
    """Customer cancels their own order."""
    permission_classes = [IsCustomer]

    def post(self, request, pk):
        order = get_object_or_404(Order.objects.filter(user=request.user), pk=pk)
        change_order_status(order.pk, Order.Status.CANCELLED, by_customer=True)
        order = orders_of(request.user).get(pk=pk)
        return Response(OrderSerializer(order).data)


class AdminOrderViewSet(viewsets.ReadOnlyModelViewSet):
    """Admin: list and view all orders, update status."""
    permission_classes = [IsAdminRole]
    serializer_class = AdminOrderSerializer
    queryset = (
        Order.objects.select_related("user", "payment").prefetch_related("items")
    )
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ["status"]
    search_fields = ["user__username", "ship_full_name"]
    ordering_fields = ["created_at", "total_amount"]

    @action(detail=True, methods=["patch"], url_path="status")
    def set_status(self, request, pk=None):
        order = self.get_object()
        serializer = OrderStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        change_order_status(order.pk, serializer.validated_data["status"])
        order = self.get_queryset().get(pk=order.pk)
        return Response(self.get_serializer(order).data)
    
class OrderPaymentView(APIView):
    """Customer views the payment of one of their orders."""
    permission_classes = [IsCustomer]

    def get(self, request, pk):
        payment = get_object_or_404(
            Payment.objects.select_related("order"),
            order_id=pk,
            order__user=request.user,
        )
        return Response(PaymentSerializer(payment).data)


class PaymentListView(generics.ListAPIView):
    """Customer views all their payments."""
    permission_classes = [IsCustomer]
    serializer_class = PaymentSerializer

    def get_queryset(self):
        return (
            Payment.objects.filter(order__user=self.request.user)
            .select_related("order")
            .order_by("-created_at")
        )


class AdminPaymentViewSet(viewsets.ReadOnlyModelViewSet):
    """Admin views all payments."""
    permission_classes = [IsAdminRole]
    serializer_class = AdminPaymentSerializer
    queryset = Payment.objects.select_related("order", "order__user").order_by("-created_at")
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ["status", "method"]
    search_fields = ["order__user__username"]
    ordering_fields = ["created_at", "amount"]
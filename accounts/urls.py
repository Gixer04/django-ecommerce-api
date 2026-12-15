from django.urls import path

from .views import (
    AdminCustomerDetailView,
    AdminCustomerListView,
    AdminLoginView,
    ChangePasswordView,
    CustomerLoginView,
    LogoutView,
    ProfileView,
    RegisterView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", CustomerLoginView.as_view(), name="customer-login"),
    path("admin/login/", AdminLoginView.as_view(), name="admin-login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
    path("admin/customers/", AdminCustomerListView.as_view(), name="admin-customer-list"),
    path("admin/customers/<int:pk>/", AdminCustomerDetailView.as_view(), name="admin-customer-detail"),
]
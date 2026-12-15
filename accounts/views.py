        
from django.contrib.auth import authenticate
from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.filters import SearchFilter
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import User
from .permissions import IsAdminRole
from .serializers import (
    ChangePasswordSerializer,
    CustomerAdminSerializer,
    LoginSerializer,
    ProfileSerializer,
    RegisterSerializer,
)


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"message": "Registration successful", "user": serializer.data},
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    required_role = None

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = authenticate(
            username=serializer.validated_data["username"],
            password=serializer.validated_data["password"],
        )

        if user is None or user.role != self.required_role:
            return Response(
                {"detail": "Invalid credentials."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        token, _ = Token.objects.get_or_create(user=user)
        return Response(
            {"token": token.key, "username": user.username, "role": user.role}
        )


class CustomerLoginView(LoginView):
    required_role = User.Role.CUSTOMER


class AdminLoginView(LoginView):
    required_role = User.Role.ADMIN


class LogoutView(APIView):
    def post(self, request):
        request.auth.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    
class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer

    def get_object(self):
        return self.request.user
    
class ChangePasswordView(APIView):
    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)

        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save()
        request.auth.delete()

        return Response(
            {"message": "Password changed. Please log in again."},
            status=status.HTTP_200_OK,
        )
        
        
class AdminCustomerListView(generics.ListAPIView):
    serializer_class = CustomerAdminSerializer
    permission_classes = [IsAdminRole]
    queryset = User.objects.filter(role=User.Role.CUSTOMER).order_by("-date_joined")
    filter_backends = [SearchFilter]
    search_fields = ["username", "email", "first_name", "last_name"]


class AdminCustomerDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = CustomerAdminSerializer
    permission_classes = [IsAdminRole]
    queryset = User.objects.filter(role=User.Role.CUSTOMER)
    http_method_names = ["get", "patch", "head", "options"]
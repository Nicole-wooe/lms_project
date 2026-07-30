from django.urls import path

from users.views import (
    CreateCoursePaymentAPIView,
    PaymentListAPIView,
    PaymentStatusAPIView,
    UserCreateAPIView,
    UserDestroyAPIView,
    UserListAPIView,
    UserRetrieveAPIView,
    UserUpdateAPIView,
)


urlpatterns = [
    # Payments
    path(
        "payments/",
        PaymentListAPIView.as_view(),
        name="payments-list",
    ),
    path(
        "payments/create/",
        CreateCoursePaymentAPIView.as_view(),
        name="payment-create",
    ),
    path(
        "payments/<int:pk>/status/",
        PaymentStatusAPIView.as_view(),
        name="payment-status",
    ),

    # Users
    path(
        "",
        UserListAPIView.as_view(),
        name="users-list",
    ),
    path(
        "register/",
        UserCreateAPIView.as_view(),
        name="user-register",
    ),
    path(
        "<int:pk>/",
        UserRetrieveAPIView.as_view(),
        name="user-detail",
    ),
    path(
        "<int:pk>/update/",
        UserUpdateAPIView.as_view(),
        name="user-update",
    ),
    path(
        "<int:pk>/delete/",
        UserDestroyAPIView.as_view(),
        name="user-delete",
    ),
]

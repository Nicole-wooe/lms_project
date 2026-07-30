import stripe
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiResponse,
    extend_schema,
)
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from materials.models import Course
from users.models import Payment, User
from users.serializers import (
    PaymentSerializer,
    UserCreateSerializer,
    UserSerializer,
)
from users.services import (
    create_stripe_price,
    create_stripe_product,
    create_stripe_session,
    retrieve_stripe_session,
)


class PaymentListAPIView(generics.ListAPIView):
    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer

    filter_backends = [
        DjangoFilterBackend,
        filters.OrderingFilter,
    ]

    filterset_fields = [
        "paid_course",
        "paid_lesson",
        "payment_method",
        "status",
    ]

    ordering_fields = [
        "payment_date",
    ]


class CreateCoursePaymentAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Создать оплату курса через Stripe",
        description=(
            "Создает Stripe Product для курса, затем Price и Checkout Session. "
            "После этого сохраняет Stripe ID и ссылку на оплату в модели Payment."
        ),
        request={
            "application/json": {
                "type": "object",
                "properties": {
                    "course": {
                        "type": "integer",
                        "description": "ID курса.",
                    },
                    "amount": {
                        "type": "number",
                        "format": "decimal",
                        "description": "Стоимость курса в рублях.",
                    },
                },
                "required": [
                    "course",
                    "amount",
                ],
            }
        },
        responses={
            201: OpenApiResponse(
                description="Платеж успешно создан.",
                examples=[
                    OpenApiExample(
                        "Успешное создание платежа",
                        value={
                            "payment_url": "https://checkout.stripe.com/...",
                            "payment": {
                                "id": 1,
                                "paid_course": 1,
                                "amount": "1500.00",
                                "payment_method": "stripe",
                                "status": "pending",
                                "stripe_product_id": "prod_...",
                                "stripe_price_id": "price_...",
                                "stripe_session_id": "cs_test_...",
                                "payment_url": "https://checkout.stripe.com/...",
                            },
                        },
                        response_only=True,
                    )
                ],
            ),
            400: OpenApiResponse(
                description="Некорректные данные."
            ),
            401: OpenApiResponse(
                description="Пользователь не авторизован."
            ),
            404: OpenApiResponse(
                description="Курс не найден."
            ),
            502: OpenApiResponse(
                description="Ошибка Stripe."
            ),
        },
    )
    def post(self, request):
        course_id = request.data.get("course")
        amount = request.data.get("amount")

        if not course_id:
            return Response(
                {"message": "Необходимо указать ID курса."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if amount in [None, ""]:
            return Response(
                {"message": "Необходимо указать стоимость курса."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            amount = float(amount)
        except (TypeError, ValueError):
            return Response(
                {"message": "Стоимость курса должна быть числом."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if amount <= 0:
            return Response(
                {"message": "Стоимость курса должна быть больше нуля."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            course = Course.objects.get(pk=course_id)
        except Course.DoesNotExist:
            return Response(
                {"message": "Курс не найден."},
                status=status.HTTP_404_NOT_FOUND,
            )

        payment = Payment.objects.create(
            user=request.user,
            paid_course=course,
            amount=amount,
            payment_method=Payment.STRIPE,
            status=Payment.STATUS_PENDING,
        )

        try:
            product = create_stripe_product(course)

            payment.stripe_product_id = product.id
            payment.save(
                update_fields=["stripe_product_id"]
            )

            price = create_stripe_price(
                amount=amount,
                product_id=product.id,
            )

            payment.stripe_price_id = price.id
            payment.save(
                update_fields=["stripe_price_id"]
            )

            session = create_stripe_session(
                price_id=price.id
            )

            payment.stripe_session_id = session.id
            payment.payment_url = session.url
            payment.save(
                update_fields=[
                    "stripe_session_id",
                    "payment_url",
                ]
            )

        except stripe.StripeError as error:
            payment.status = Payment.STATUS_FAILED
            payment.save(
                update_fields=["status"]
            )

            return Response(
                {
                    "message": "Ошибка Stripe.",
                    "error": str(error),
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )

        serializer = PaymentSerializer(payment)

        return Response(
            {
                "payment_url": payment.payment_url,
                "payment": serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )


class PaymentStatusAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Проверить статус Stripe-платежа",
        description=(
            "Получает Checkout Session из Stripe по сохраненному session_id "
            "и синхронизирует статус платежа в модели Payment."
        ),
        responses={
            200: PaymentSerializer,
            401: OpenApiResponse(
                description="Пользователь не авторизован."
            ),
            404: OpenApiResponse(
                description="Платеж не найден."
            ),
            502: OpenApiResponse(
                description="Ошибка Stripe."
            ),
        },
    )
    def get(self, request, pk):
        try:
            payment = Payment.objects.get(
                pk=pk,
                user=request.user,
            )
        except Payment.DoesNotExist:
            return Response(
                {"message": "Платеж не найден."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not payment.stripe_session_id:
            return Response(
                {"message": "У платежа отсутствует Stripe Session ID."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            session = retrieve_stripe_session(
                payment.stripe_session_id
            )

        except stripe.StripeError as error:
            payment.status = Payment.STATUS_FAILED
            payment.save(
                update_fields=["status"]
            )

            return Response(
                {
                    "message": "Ошибка Stripe.",
                    "error": str(error),
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if session.payment_status in [
            "paid",
            "no_payment_required",
        ]:
            payment.status = Payment.STATUS_PAID

        elif session.payment_status == "unpaid":
            payment.status = Payment.STATUS_PENDING

        payment.save(
            update_fields=["status"]
        )

        serializer = PaymentSerializer(payment)

        return Response(
            {
                "stripe_payment_status": session.payment_status,
                "stripe_session_status": session.status,
                "payment": serializer.data,
            },
            status=status.HTTP_200_OK,
        )


class UserListAPIView(generics.ListAPIView):
    queryset = User.objects.all()
    serializer_class = UserSerializer


class UserRetrieveAPIView(generics.RetrieveAPIView):
    queryset = User.objects.all()
    serializer_class = UserSerializer


class UserCreateAPIView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = UserCreateSerializer
    permission_classes = [AllowAny]


class UserUpdateAPIView(generics.UpdateAPIView):
    queryset = User.objects.all()
    serializer_class = UserSerializer


class UserDestroyAPIView(generics.DestroyAPIView):
    queryset = User.objects.all()
    serializer_class = UserSerializer

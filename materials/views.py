from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import generics, status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from materials.models import Course, Lesson, Subscription
from materials.paginators import MaterialsPagination
from materials.permissions import IsModerator, IsNotModerator, IsOwner
from materials.serializers import CourseSerializer, LessonSerializer
from materials.tasks import send_course_update_email


def is_moderator(user):
    return user.groups.filter(name="Moderators").exists()


@extend_schema_view(
    list=extend_schema(
        summary="Получить список курсов",
        description="Возвращает список курсов, доступных текущему пользователю.",
        responses={
            200: CourseSerializer(many=True),
            401: OpenApiResponse(
                description="Пользователь не авторизован."
            ),
        },
    ),
    retrieve=extend_schema(
        summary="Получить курс",
        description="Возвращает подробную информацию о выбранном курсе.",
        responses={
            200: CourseSerializer,
            401: OpenApiResponse(
                description="Пользователь не авторизован."
            ),
            403: OpenApiResponse(
                description="Недостаточно прав для просмотра курса."
            ),
            404: OpenApiResponse(
                description="Курс не найден."
            ),
        },
    ),
    create=extend_schema(
        summary="Создать курс",
        description=(
            "Создает новый курс. "
            "Владельцем становится текущий пользователь."
        ),
        request=CourseSerializer,
        responses={
            201: CourseSerializer,
            400: OpenApiResponse(
                description="Переданы некорректные данные."
            ),
            401: OpenApiResponse(
                description="Пользователь не авторизован."
            ),
            403: OpenApiResponse(
                description="Модератор не может создавать курс."
            ),
        },
    ),
    update=extend_schema(
        summary="Полностью обновить курс",
        description="Полностью обновляет данные существующего курса.",
        request=CourseSerializer,
        responses={
            200: CourseSerializer,
            400: OpenApiResponse(
                description="Переданы некорректные данные."
            ),
            401: OpenApiResponse(
                description="Пользователь не авторизован."
            ),
            403: OpenApiResponse(
                description="Недостаточно прав."
            ),
            404: OpenApiResponse(
                description="Курс не найден."
            ),
        },
    ),
    partial_update=extend_schema(
        summary="Частично обновить курс",
        description="Частично обновляет данные существующего курса.",
        request=CourseSerializer,
        responses={
            200: CourseSerializer,
            400: OpenApiResponse(
                description="Переданы некорректные данные."
            ),
            401: OpenApiResponse(
                description="Пользователь не авторизован."
            ),
            403: OpenApiResponse(
                description="Недостаточно прав."
            ),
            404: OpenApiResponse(
                description="Курс не найден."
            ),
        },
    ),
    destroy=extend_schema(
        summary="Удалить курс",
        description="Удаляет курс. Удаление доступно владельцу курса.",
        responses={
            204: OpenApiResponse(
                description="Курс успешно удален."
            ),
            401: OpenApiResponse(
                description="Пользователь не авторизован."
            ),
            403: OpenApiResponse(
                description="Недостаточно прав."
            ),
            404: OpenApiResponse(
                description="Курс не найден."
            ),
        },
    ),
)
class CourseViewSet(viewsets.ModelViewSet):
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    pagination_class = MaterialsPagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Course.objects.none()

        if is_moderator(self.request.user):
            return Course.objects.all()

        return Course.objects.filter(owner=self.request.user)

    def get_permissions(self):
        if self.action == "create":
            permission_classes = [
                IsAuthenticated,
                IsNotModerator,
            ]

        elif self.action == "destroy":
            permission_classes = [
                IsAuthenticated,
                IsNotModerator,
                IsOwner,
            ]

        elif self.action in [
            "retrieve",
            "update",
            "partial_update",
        ]:
            permission_classes = [
                IsAuthenticated,
                IsModerator | IsOwner,
            ]

        else:
            permission_classes = [IsAuthenticated]

        return [permission() for permission in permission_classes]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def perform_update(self, serializer):
        course = serializer.save()

        transaction.on_commit(
            lambda: send_course_update_email.delay(course.pk)
        )


@extend_schema_view(
    get=extend_schema(
        summary="Получить список уроков",
        description="Возвращает список уроков, доступных текущему пользователю.",
        responses={
            200: LessonSerializer(many=True),
            401: OpenApiResponse(
                description="Пользователь не авторизован."
            ),
        },
    ),
    post=extend_schema(
        summary="Создать урок",
        description=(
            "Создает новый урок. "
            "В поле video_url разрешены только ссылки YouTube."
        ),
        request=LessonSerializer,
        responses={
            201: LessonSerializer,
            400: OpenApiResponse(
                description="Некорректные данные или запрещенная ссылка."
            ),
            401: OpenApiResponse(
                description="Пользователь не авторизован."
            ),
            403: OpenApiResponse(
                description="Модератор не может создавать урок."
            ),
        },
    ),
)
class LessonListCreateAPIView(generics.ListCreateAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer
    pagination_class = MaterialsPagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Lesson.objects.none()

        if is_moderator(self.request.user):
            return Lesson.objects.all()

        return Lesson.objects.filter(owner=self.request.user)

    def get_permissions(self):
        if self.request.method == "POST":
            permission_classes = [
                IsAuthenticated,
                IsNotModerator,
            ]
        else:
            permission_classes = [IsAuthenticated]

        return [permission() for permission in permission_classes]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


@extend_schema(
    summary="Получить урок",
    description="Возвращает подробную информацию о выбранном уроке.",
    responses={
        200: LessonSerializer,
        401: OpenApiResponse(
            description="Пользователь не авторизован."
        ),
        403: OpenApiResponse(
            description="Недостаточно прав."
        ),
        404: OpenApiResponse(
            description="Урок не найден."
        ),
    },
)
class LessonRetrieveAPIView(generics.RetrieveAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer
    permission_classes = [
        IsAuthenticated,
        IsModerator | IsOwner,
    ]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Lesson.objects.none()

        if is_moderator(self.request.user):
            return Lesson.objects.all()

        return Lesson.objects.filter(owner=self.request.user)


@extend_schema(
    summary="Обновить урок",
    description="Изменяет данные выбранного урока.",
    request=LessonSerializer,
    responses={
        200: LessonSerializer,
        400: OpenApiResponse(
            description="Некорректные данные или запрещенная ссылка."
        ),
        401: OpenApiResponse(
            description="Пользователь не авторизован."
        ),
        403: OpenApiResponse(
            description="Недостаточно прав."
        ),
        404: OpenApiResponse(
            description="Урок не найден."
        ),
    },
)
class LessonUpdateAPIView(generics.UpdateAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer
    permission_classes = [
        IsAuthenticated,
        IsModerator | IsOwner,
    ]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Lesson.objects.none()

        if is_moderator(self.request.user):
            return Lesson.objects.all()

        return Lesson.objects.filter(owner=self.request.user)

    def perform_update(self, serializer):
        lesson = serializer.instance
        course = lesson.course

        previous_course_update = course.updated_at

        serializer.save()

        now = timezone.now()

        if (
            previous_course_update is None
            or now - previous_course_update >= timedelta(hours=4)
        ):
            Course.objects.filter(
                pk=course.pk
            ).update(
                updated_at=now
            )

            transaction.on_commit(
                lambda: send_course_update_email.delay(course.pk)
            )


@extend_schema(
    summary="Удалить урок",
    description="Удаляет выбранный урок. Доступно владельцу урока.",
    responses={
        204: OpenApiResponse(
            description="Урок успешно удален."
        ),
        401: OpenApiResponse(
            description="Пользователь не авторизован."
        ),
        403: OpenApiResponse(
            description="Недостаточно прав."
        ),
        404: OpenApiResponse(
            description="Урок не найден."
        ),
    },
)
class LessonDestroyAPIView(generics.DestroyAPIView):
    queryset = Lesson.objects.all()
    serializer_class = LessonSerializer
    permission_classes = [
        IsAuthenticated,
        IsNotModerator,
        IsOwner,
    ]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Lesson.objects.none()

        return Lesson.objects.filter(owner=self.request.user)


class SubscriptionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Добавить или удалить подписку на курс",
        description=(
            "Если подписки на курс нет — она создается. "
            "Если подписка уже существует — она удаляется."
        ),
        request={
            "application/json": {
                "type": "object",
                "properties": {
                    "course": {
                        "type": "integer",
                        "description": "ID курса.",
                    }
                },
                "required": ["course"],
            }
        },
        responses={
            201: OpenApiResponse(
                description="Подписка добавлена.",
                examples=[
                    OpenApiExample(
                        "Подписка добавлена",
                        value={
                            "message": "Подписка добавлена."
                        },
                        response_only=True,
                    )
                ],
            ),
            200: OpenApiResponse(
                description="Подписка удалена.",
                examples=[
                    OpenApiExample(
                        "Подписка удалена",
                        value={
                            "message": "Подписка удалена."
                        },
                        response_only=True,
                    )
                ],
            ),
            400: OpenApiResponse(
                description="Не указан ID курса.",
                examples=[
                    OpenApiExample(
                        "Не указан курс",
                        value={
                            "message": "Необходимо указать ID курса."
                        },
                        response_only=True,
                    )
                ],
            ),
            401: OpenApiResponse(
                description="Пользователь не авторизован."
            ),
            404: OpenApiResponse(
                description="Курс не найден.",
                examples=[
                    OpenApiExample(
                        "Курс не найден",
                        value={
                            "message": "Курс не найден."
                        },
                        response_only=True,
                    )
                ],
            ),
        },
    )
    def post(self, request):
        course_id = request.data.get("course")

        if not course_id:
            return Response(
                {"message": "Необходимо указать ID курса."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            course = Course.objects.get(pk=course_id)
        except Course.DoesNotExist:
            return Response(
                {"message": "Курс не найден."},
                status=status.HTTP_404_NOT_FOUND,
            )

        subscription = Subscription.objects.filter(
            user=request.user,
            course=course,
        )

        if subscription.exists():
            subscription.delete()

            return Response(
                {"message": "Подписка удалена."},
                status=status.HTTP_200_OK,
            )

        Subscription.objects.create(
            user=request.user,
            course=course,
        )

        return Response(
            {"message": "Подписка добавлена."},
            status=status.HTTP_201_CREATED,
        )

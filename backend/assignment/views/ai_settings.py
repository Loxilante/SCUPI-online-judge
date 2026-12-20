from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from course.scoped import CourseScopedView
from user.permissions import IsTeacherOrAdministrator

from ..models import APIKey
from ..serializers import AI_SETTING_FIELDS, APIKeySerializer, ProblemAISettingsSerializer


class APIKeyView(APIView):
    """当前用户的 API Key。路由：home/user/apikeys/"""

    permission_classes = [IsAuthenticated, IsTeacherOrAdministrator]

    def get(self, request, *args, **kwargs):
        keys = APIKey.objects.filter(user=request.user).order_by('id')
        return Response(APIKeySerializer(keys, many=True).data)

    def post(self, request, *args, **kwargs):
        serializer = APIKeySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(user=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class APIKeyDetailView(APIView):
    """单个 API Key。路由：home/user/apikeys/<int:id>/。修改和删除需要再次输入密码"""

    permission_classes = [IsAuthenticated, IsTeacherOrAdministrator]

    def get_object(self):
        return get_object_or_404(APIKey, id=self.kwargs['id'], user=self.request.user)

    def confirm_password(self):
        password = self.request.data.get('password')
        if not password or not isinstance(password, str):
            raise ValidationError({'error': 'password is required'})
        if not self.request.user.check_password(password):
            raise PermissionDenied({'error': 'password is incorrect'})

    def get(self, request, *args, **kwargs):
        return Response(APIKeySerializer(self.get_object()).data)

    def put(self, request, *args, **kwargs):
        self.confirm_password()
        serializer = APIKeySerializer(self.get_object(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, *args, **kwargs):
        self.confirm_password()
        self.get_object().delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProblemAISettingsView(CourseScopedView):
    """题目的 AI 评审设置。路由：home/<str:coursename>/<str:assignmentname>/ai/<int:problem_id>/"""

    staff_methods = frozenset({'GET', 'POST', 'PUT', 'DELETE'})

    def get(self, request, *args, **kwargs):
        return Response(ProblemAISettingsSerializer(self.problem).data)

    def put(self, request, *args, **kwargs):
        serializer = ProblemAISettingsSerializer(self.problem, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def post(self, request, *args, **kwargs):
        return self.put(request, *args, **kwargs)

    def delete(self, request, *args, **kwargs):
        for name in AI_SETTING_FIELDS:
            setattr(self.problem, name, '')
        self.problem.save(update_fields=AI_SETTING_FIELDS)
        return Response(status=status.HTTP_204_NO_CONTENT)

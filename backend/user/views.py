"""用户系统：登录、注销、续期，以及账户的增删改查。

用户分为 administrator、teacher、student 三种角色，见 roles.py。
登录后得到 access 和 refresh 两个 token：access 放在请求头中用于认证，过期后用 refresh 换取新的。
账户沿用 Django 的 User 模型，username 为学号，first_name 为中文名。
"""
from django.contrib import auth
from django.contrib.auth.models import Group, User
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .roles import ROLES, STUDENT, get_role, is_administrator, is_staff_member


class LoginView(APIView):
    """登录。路由：login/。api编号：01"""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        user = auth.authenticate(
            request, username=request.data.get('username'), password=request.data.get('password'),
        )
        if user is None:
            return Response({'error': 'Invalid username or password'}, status=status.HTTP_401_UNAUTHORIZED)
        refresh = RefreshToken.for_user(user)
        return Response({
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'role': get_role(user),
            'first_name': user.first_name,
            'username': user.username,
        })


class LogoutView(APIView):
    """注销，使传入的 refresh token 失效。路由：logout/。api编号：02

    不要求登录：access token 过期后也应当能够注销。
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        try:
            RefreshToken(request.data.get('refresh')).blacklist()
        except TokenError:
            pass  # 已经失效的 token 不需要处理
        return Response(status=status.HTTP_204_NO_CONTENT)


class TokenRefreshView(APIView):
    """用 refresh token 换取新的 access token。路由：refresh/。api编号：03"""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        serializer = TokenRefreshSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except (TokenError, AuthenticationFailed, User.DoesNotExist):
            return Response({'error': '登录已过期，请重新登录'}, status=status.HTTP_401_UNAUTHORIZED)
        return Response({'access': serializer.validated_data['access']})


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['username', 'email', 'first_name']


class NewUserSerializer(serializers.Serializer):
    new_username = serializers.CharField(max_length=150, validators=User._meta.get_field('username').validators)
    new_user_password = serializers.CharField(max_length=128, trim_whitespace=False)
    new_user_email = serializers.EmailField(required=False, allow_blank=True, default='')
    new_user_first_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default='')
    new_user_group = serializers.CharField(required=False, allow_blank=True, default=STUDENT)

    def validate_new_user_group(self, value):
        value = value or STUDENT
        if value not in ROLES:
            raise serializers.ValidationError('unknown group')
        return value


class UserView(APIView):
    """路由：home/user/ 和 home/user/<str:username>/"""

    permission_classes = [IsAuthenticated]

    def require_administrator(self):
        if not is_administrator(self.request.user):
            raise PermissionDenied('只有管理员可以执行此操作')

    def get(self, request, *args, **kwargs):
        """
        home/user/<str:username>/：单个用户的信息，学生只能查看自己。api编号：04
        home/user/：所有用户的信息，仅教师和管理员。api编号：05
        """
        username = kwargs.get('username')
        if username != request.user.username and not is_staff_member(request.user):
            raise PermissionDenied("You don't have permission to view user")
        if username is None:
            return Response(UserSerializer(User.objects.order_by('id'), many=True).data)
        return Response(UserSerializer(get_object_or_404(User, username=username)).data)

    def put(self, request, *args, **kwargs):
        """修改密码。路由：home/user/<str:username>/。api编号：06

        用户只能修改自己的密码，且需要正确的旧密码。管理员修改他人密码时 old_password 可以随意填写。
        修改后该用户之前的 token 全部失效，需要重新登录。
        """
        user = request.user
        if kwargs.get('username') != user.username:
            self.require_administrator()
            user = get_object_or_404(User, username=kwargs.get('username'))

        old_password, new_password = request.data.get('old_password'), request.data.get('new_password')
        if not all(isinstance(value, str) and value for value in (old_password, new_password)):
            raise ValidationError({'error': 'Old password and new password are required.'})
        if user == request.user and not user.check_password(old_password):
            raise ValidationError({'error': 'Old password is incorrect.'})
        user.set_password(new_password)
        user.save(update_fields=['password'])
        return Response({'success': 'Password updated successfully, please log in again.'})

    def post(self, request, *args, **kwargs):
        """创建用户，仅管理员。路由：home/user/。api编号：07"""
        self.require_administrator()
        serializer = NewUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=data['new_username'], password=data['new_user_password'],
                    email=data['new_user_email'], first_name=data['new_user_first_name'],
                )
                group, _ = Group.objects.get_or_create(name=data['new_user_group'])
                user.groups.add(group)
        except IntegrityError:
            raise ValidationError({'error': 'User already exists'}) from None
        return Response({'success': 'User created successfully'})

    def delete(self, request, *args, **kwargs):
        """删除用户，仅管理员。路由：home/user/。api编号：08"""
        self.require_administrator()
        user = User.objects.filter(username=request.data.get('delete_username')).first()
        if user is None:
            return Response({'error': 'Invalid username'}, status=status.HTTP_400_BAD_REQUEST)
        user.delete()
        return Response({'success': 'User deleted successfully'})

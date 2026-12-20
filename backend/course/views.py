from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from user.roles import ROLES, is_administrator

from .models import Course, Message, MessageRead, validate_course_name


class CourseSerializer(serializers.Serializer):
    course_name = serializers.CharField(max_length=100)
    students_list = serializers.ListField(child=serializers.CharField(max_length=150))


class MemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['username', 'first_name']


def find_users(usernames):
    """按学号取出用户，有任何一个不存在就报错。"""
    wanted = set(usernames)
    users = list(User.objects.filter(username__in=wanted))
    missing = wanted - {user.username for user in users}
    if missing:
        raise ValidationError({'error': f'用户不存在：{", ".join(sorted(missing))}'})
    return users


class CourseView(APIView):
    """课程的增删改查。增删改仅限管理员。

    路由：home/ 和 home/<str:coursename>/member/
    """

    permission_classes = [IsAuthenticated]

    def require_administrator(self):
        if not is_administrator(self.request.user):
            raise PermissionDenied('只有管理员可以管理课程')

    def post(self, request, *args, **kwargs):
        """创建课程。路由：home/。api编号：09"""
        self.require_administrator()
        serializer = CourseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        name = serializer.validated_data['course_name']
        try:
            validate_course_name(name)
        except DjangoValidationError as error:
            raise ValidationError({'error': error.messages[0]}) from None
        members = find_users(serializer.validated_data['students_list'])

        with transaction.atomic():
            course, created = Course.objects.get_or_create(name=name)
            if not created:
                raise ValidationError({'error': 'Invalid course name'})
            course.members.set(members)
        return Response({'success': 'Course created successfully'})

    def delete(self, request, *args, **kwargs):
        """删除课程。路由：home/。api编号：10"""
        self.require_administrator()
        deleted, _ = Course.objects.filter(name=request.data.get('course_name')).delete()
        if not deleted:
            return Response({'error': 'Course not found'}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'success': 'Course deleted successfully'})

    def put(self, request, *args, **kwargs):
        """编辑课程成员，students_list 为修改后的完整名单。

        路由：home/<str:coursename>/member/。api编号：11
        """
        self.require_administrator()
        course = get_object_or_404(Course, name=kwargs.get('coursename'))
        serializer = CourseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        course.members.set(find_users(serializer.validated_data['students_list']))
        return Response({'success': 'Group update successfully'})

    def get(self, request, *args, **kwargs):
        """
        home/<str:coursename>/member/：获取课程成员，仅限课程成员和管理员。api编号：12
        home/：获取自己加入的课程，管理员可以看到所有课程。api编号：13
        """
        administrator = is_administrator(request.user)
        if 'coursename' not in kwargs:
            courses = Course.objects.all() if administrator else request.user.courses.all()
            return Response([{'course_name': course.name} for course in courses])

        course = get_object_or_404(Course, name=kwargs['coursename'])
        if not administrator and not course.members.filter(pk=request.user.pk).exists():
            raise PermissionDenied("You don't have permission to visit this course")
        return Response(MemberSerializer(course.members.order_by('id'), many=True).data)


class MessageSerializer(serializers.ModelSerializer):
    receiver = serializers.ListField(child=serializers.CharField(max_length=150), required=False, allow_null=True)
    # 课程名，或 administrator、teacher、student 三个角色名
    receive_group = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)

    class Meta:
        model = Message
        fields = ['level', 'title', 'content', 'receiver', 'receive_group']


class MessageView(APIView):
    """消息系统，类似邮件，可以发给若干用户，或发给课程、角色中的所有人。"""

    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        """
        message/0/：自己发送的消息。api编号：14
        message/1/：自己收到的消息。api编号：15
        """
        if kwargs.get('received'):
            received = MessageRead.objects.filter(user=request.user).select_related('message__sender').order_by('id')
            return Response([
                {**item.message.to_dict(), 'id': item.message_id, 'is_read': item.is_read} for item in received
            ])
        sent = Message.objects.filter(sender=request.user).select_related('sender')
        return Response([{**message.to_dict(), 'id': message.id} for message in sent])

    def post(self, request, *args, **kwargs):
        """发送消息。路由：message/。api编号：16"""
        serializer = MessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data.get('receiver') is not None:
            receivers = find_users(data['receiver'])
        elif data.get('receive_group') is not None:
            receivers = self.members_of(data['receive_group'])
        else:
            raise ValidationError({'error': 'invalid request'})

        with transaction.atomic():
            message = Message.objects.create(
                sender=request.user, level=data.get('level', Message.ORDINARY),
                title=data['title'], content=data['content'],
            )
            MessageRead.objects.bulk_create([MessageRead(message=message, user=user) for user in receivers])
        return Response({'success': 'Create message successfully'})

    @staticmethod
    def members_of(names):
        users = set()
        for name in names:
            if name in ROLES:
                users.update(User.objects.filter(groups__in=Group.objects.filter(name=name)))
            elif course := Course.objects.filter(name=name).first():
                users.update(course.members.all())
            else:
                raise NotFound('group not exist')
        return users

    def put(self, request, *args, **kwargs):
        """标记消息为已读。路由：message/。api编号：17"""
        updated = MessageRead.objects.filter(user=request.user, message_id=self.message_id()).update(is_read=True)
        if not updated:
            return Response({'error': 'message not exist'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'success': 'change is_read to True'})

    def delete(self, request, *args, **kwargs):
        """删除自己发送的消息。路由：message/。api编号：18"""
        message = Message.objects.filter(id=self.message_id()).first()
        if message is None:
            return Response({'error': 'message not found'}, status=status.HTTP_404_NOT_FOUND)
        if message.sender_id != request.user.id:
            raise PermissionDenied('You do not have permission to delete this message')
        message.delete()
        return Response({'success': 'Delete message successfully'}, status=status.HTTP_204_NO_CONTENT)

    def message_id(self):
        value = self.request.data.get('message_id')
        if not str(value).isdecimal():
            raise ValidationError({'error': 'message_id is required'})
        return value

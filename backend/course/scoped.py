from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from user.roles import is_administrator, is_staff_member

from .models import Course


class CourseScopedView(APIView):
    """URL 中带有课程的视图的基类。

    处理请求前完成权限检查，并沿 URL 逐级取出 self.course、self.assignment、self.problem。
    每一级都只在上一级的范围内查找，因此不可能访问到其他课程的数据。
    子类应当使用这些属性，而不是用 id 直接查询 Problem 等模型。
    """

    permission_classes = [IsAuthenticated]
    # 只有教师和管理员可以使用的方法
    staff_methods = frozenset()

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.is_staff = is_staff_member(request.user)
        if request.method in self.staff_methods:
            self.require_staff()

        self.course = get_object_or_404(Course, name=kwargs['coursename'])
        is_member = self.course.members.filter(pk=request.user.pk).exists()
        if not is_member and not is_administrator(request.user):
            raise PermissionDenied('你不在这门课程中')

        if 'assignmentname' in kwargs:
            self.assignment = get_object_or_404(self.course.assignments, name=kwargs['assignmentname'])
        if 'problem_id' in kwargs:
            self.problem = get_object_or_404(self.assignment.problems, id=kwargs['problem_id'])

    def require_staff(self):
        if not self.is_staff:
            raise PermissionDenied('只有教师和管理员可以执行此操作')

    def require_self_or_staff(self, username):
        """学生只能访问自己的数据"""
        if username != self.request.user.username:
            self.require_staff()

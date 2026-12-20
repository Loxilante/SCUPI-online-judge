from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from course.scoped import CourseScopedView

from ..models import APIKey, Problem
from ..scores import best_scores
from ..serializers import (
    CodeAnswerSerializer,
    ImageSerializer,
    ProblemSerializer,
    ProblemStudentSerializer,
)
from .bulk import delete_all, require_rows, update_all


class ProblemView(CourseScopedView):
    """题目的增删改查。路由：home/<str:coursename>/<str:assignmentname>/

    题目有简答题（text）、选择题（choice）、编程题（programming）三种。
    编程题的测试用例通过 CodeAnswerView 设置，图片通过 ImageView 设置。
    """

    staff_methods = frozenset({'POST', 'PUT', 'DELETE'})

    def check_keys(self, rows):
        """只能选用自己的 API Key。题目上已有的 Key 可以原样保留，便于其他教师编辑题目。"""
        owned = {str(key) for key in APIKey.objects.filter(user=self.request.user).values_list('id', flat=True)}
        current = {
            (str(problem_id), str(key_id))
            for problem_id, key_id in self.assignment.problems.values_list('id', 'selected_key_id')
        }
        for row in require_rows(rows):
            key_id = row.get('selected_key')
            if key_id and str(key_id) not in owned and (str(row.get('id')), str(key_id)) not in current:
                raise PermissionDenied('只能选择自己的 API Key')

    def get(self, request, *args, **kwargs):
        """获取作业中的题目，可用 problem_id 参数指定一题。api编号：24, 44

        学生要在作业截止后才能看到答案。
        """
        problems = self.assignment.problems.order_by('id')
        problem_id = request.query_params.get('problem_id')
        if problem_id is not None:
            if not problem_id.isdecimal():
                raise NotFound()
            problems = problems.filter(id=problem_id)

        show_answers = self.is_staff or self.assignment.due_date <= timezone.now()
        serializer_class = ProblemSerializer if show_answers else ProblemStudentSerializer
        data = serializer_class(problems, many=True).data
        scores = best_scores([row['id'] for row in data], [request.user.id])
        for row in data:
            row['score_get'] = scores.get((request.user.id, row['id'])) or 0
        return Response(data)

    def post(self, request, *args, **kwargs):
        """在作业中布置题目，可以同时布置多题。api编号：23"""
        self.check_keys(request.data)
        serializer = ProblemSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            serializer.save(assignment=self.assignment)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def put(self, request, *args, **kwargs):
        """修改作业中的题目。api编号：25"""
        self.check_keys(request.data)
        return Response(update_all(self.assignment.problems, ProblemSerializer, request.data))

    def delete(self, request, *args, **kwargs):
        """删除作业中的题目。api编号：26"""
        delete_all(self.assignment.problems, request.data.get('delete_id'))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ImageView(CourseScopedView):
    """题目图片。路由：home/<str:coursename>/<str:assignmentname>/image/<int:problem_id>/"""

    staff_methods = frozenset({'POST', 'DELETE'})

    def post(self, request, *args, **kwargs):
        """上传图片，图片归属 URL 中的题目。api编号：27"""
        if not hasattr(request.data, 'getlist'):
            raise ValidationError({'error': 'multipart form expected'})
        rows = [
            {'image': image, 'name': name}
            for image, name in zip(request.data.getlist('image'), request.data.getlist('name'))
        ]
        serializer = ImageSerializer(data=rows, many=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(problem=self.problem)
        return Response(status=status.HTTP_200_OK)

    def get(self, request, *args, **kwargs):
        """查看图片。api编号：28"""
        return Response(ImageSerializer(self.problem.image_set.order_by('id'), many=True).data)

    def delete(self, request, *args, **kwargs):
        """删除图片。api编号：29"""
        delete_all(self.problem.image_set, request.data.get('image_id'))
        return Response(status=status.HTTP_204_NO_CONTENT)


class CodeAnswerView(CourseScopedView):
    """编程题的测试用例。路由：home/<str:coursename>/<str:assignmentname>/programming/<int:problem_id>/"""

    staff_methods = frozenset({'GET', 'POST', 'PUT', 'DELETE'})

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if self.problem.type != Problem.PROGRAMMING:
            raise ValidationError({'error': 'this problem is not programming'})

    def post(self, request, *args, **kwargs):
        """添加测试用例。api编号：30"""
        serializer = CodeAnswerSerializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            serializer.save(problem=self.problem)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def get(self, request, *args, **kwargs):
        """获取测试用例。api编号：31"""
        return Response(CodeAnswerSerializer(self.problem.codeanswer_set.order_by('id'), many=True).data)

    def put(self, request, *args, **kwargs):
        """修改测试用例。api编号：32"""
        return Response(update_all(self.problem.codeanswer_set, CodeAnswerSerializer, request.data))

    def delete(self, request, *args, **kwargs):
        """删除测试用例。api编号：33"""
        delete_all(self.problem.codeanswer_set, request.data.get('delete_id'))
        return Response(status=status.HTTP_204_NO_CONTENT)

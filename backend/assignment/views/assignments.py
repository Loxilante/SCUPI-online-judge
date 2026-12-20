from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response

from course.scoped import CourseScopedView

from ..models import Problem
from ..scores import best_scores
from ..serializers import AssignmentSerializer


class AssignmentView(CourseScopedView):
    """作业的增删改查。路由：home/<str:coursename>/"""

    staff_methods = frozenset({'POST', 'PUT', 'DELETE'})

    def get(self, request, *args, **kwargs):
        """获取课程中布置的作业，附带总分和自己的得分。api编号：19"""
        assignments = list(self.course.assignments.order_by('id'))
        problems = list(
            Problem.objects.filter(assignment__course=self.course).values_list('id', 'assignment_id', 'score')
        )
        scores = best_scores([problem_id for problem_id, _, _ in problems], [request.user.id])

        totals = {item.id: [0, 0] for item in assignments}
        for problem_id, assignment_id, full_score in problems:
            totals[assignment_id][0] += full_score
            totals[assignment_id][1] += scores.get((request.user.id, problem_id)) or 0

        data = AssignmentSerializer(assignments, many=True).data
        for row, item in zip(data, assignments):
            row['sum_score'], row['score_get'] = totals[item.id]
        return Response(data)

    def post(self, request, *args, **kwargs):
        """布置作业。api编号：20"""
        serializer = AssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                serializer.save(course=self.course)
        except IntegrityError:
            return Response({'error': 'assignment exist'}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def put(self, request, *args, **kwargs):
        """更改作业信息，用 name 指定作业。api编号：21"""
        assignment = get_object_or_404(self.course.assignments, name=request.data.get('name'))
        serializer = AssignmentSerializer(assignment, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, *args, **kwargs):
        """删除作业，用 name 指定作业。api编号：22"""
        get_object_or_404(self.course.assignments, name=request.data.get('name')).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

from django.contrib.auth.models import User
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response

from course.scoped import CourseScopedView

from ..models import Submission
from ..scores import best_scores, total_score
from ..serializers import GradingSerializer, SubmissionSerializer
from .bulk import delete_all


class QuestionDetailView(CourseScopedView):
    """提交记录的查询与批改。

    路由：home/<str:coursename>/<str:assignmentname>/<int:problem_id>/
          home/<str:coursename>/<str:assignmentname>/<int:problem_id>/<str:student>/
    """

    staff_methods = frozenset({'PUT', 'DELETE'})

    def get(self, request, *args, **kwargs):
        """
        student 为 all：每位成员在该题的最新提交，仅教师和管理员。api编号：35
        student 为学号：该学生在该题的全部提交，学生只能看自己的。api编号：36
        """
        student = kwargs.get('student', request.user.username)
        if student == 'all':
            self.require_staff()
            return Response(self.latest_submissions())
        self.require_self_or_staff(student)
        user = get_object_or_404(User, username=student)
        submissions = self.problem.submission_set.filter(user=user).order_by('id')
        return Response(SubmissionSerializer(submissions, many=True).data)

    def latest_submissions(self):
        members = list(self.course.members.order_by('id'))
        latest = {
            submission.user_id: submission
            for submission in self.problem.submission_set.filter(user__in=members).order_by('submit_time', 'id')
        }
        empty = dict.fromkeys(SubmissionSerializer.Meta.fields)
        rows = []
        for member in members:
            submission = latest.get(member.id)
            row = SubmissionSerializer(submission).data if submission else empty
            rows.append({**row, 'username': member.username, 'first_name': member.first_name})
        return rows

    def put(self, request, *args, **kwargs):
        """批改：设置得分和评语，也可以修改 AI 参考分。api编号：37"""
        submission_id = request.data.get('submission_id')
        if not str(submission_id).isdecimal():
            return Response({'error': 'submission_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            submission = get_object_or_404(
                self.problem.submission_set.select_for_update(), id=submission_id
            )
            if submission.status in (Submission.PENDING, Submission.JUDGING):
                return Response({'error': '正在判题，请稍后再批改'}, status=status.HTTP_409_CONFLICT)
            serializer = GradingSerializer(submission, data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save(status=Submission.DONE)
        return Response({'success': 'score and comment updated'})

    def delete(self, request, *args, **kwargs):
        """删除答题记录。api编号：38"""
        delete_all(self.problem.submission_set, request.data.get('delete_id'))
        return Response(status=status.HTTP_204_NO_CONTENT)


class GetAssignmentScoreView(CourseScopedView):
    """路由：home/<str:coursename>/<str:assignmentname>/getscore/[<str:student>/]"""

    def get(self, request, *args, **kwargs):
        """
        带 student：该学生每道题的得分，学生只能看自己的。api编号：39
        不带 student：作业设定的总分。api编号：40
        """
        problems = list(self.assignment.problems.order_by('id'))
        if 'student' not in kwargs:
            return Response({'sumscore': sum(problem.score for problem in problems)})

        self.require_self_or_staff(kwargs['student'])
        user = get_object_or_404(User, username=kwargs['student'])
        scores = best_scores([problem.id for problem in problems], [user.id])
        return Response([
            {'problem_id': problem.id, 'title': problem.title, 'score': scores.get((user.id, problem.id), 0)}
            for problem in problems
        ])


class GetStuScoreView(CourseScopedView):
    """路由：home/<str:coursename>/<str:assignmentname>/getstuscore/<str:student>/"""

    def get(self, request, *args, **kwargs):
        """
        student 为学号：该学生的作业总得分，学生只能看自己的。api编号：41
        student 为 all：所有成员的作业总得分，仅教师和管理员。api编号：42
        """
        student = kwargs['student']
        assignment = {'assignment_id': self.assignment.id, 'assignment_name': self.assignment.name}
        problem_ids = list(self.assignment.problems.values_list('id', flat=True))

        if student != 'all':
            self.require_self_or_staff(student)
            user = get_object_or_404(User, username=student)
            scores = best_scores(problem_ids, [user.id])
            return Response({**assignment, 'score': total_score(scores, user.id, problem_ids)})

        self.require_staff()
        members = list(self.course.members.order_by('id'))
        scores = best_scores(problem_ids, [member.id for member in members])
        return Response([
            {
                **assignment,
                'username': member.username,
                'first_name': member.first_name,
                'score': total_score(scores, member.id, problem_ids),
            }
            for member in members
        ])

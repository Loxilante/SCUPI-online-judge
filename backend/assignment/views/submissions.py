from collections import Counter
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from course.scoped import CourseScopedView

from ..answers import InvalidAnswer, parse_code, parse_selected
from ..models import CodeRun, Problem, Submission
from ..serializers import CodeRunSerializer
from ..tasks import QueueUnavailable, enqueue, judge_submission, run_code

QUEUE_UNAVAILABLE = '判题服务暂时不可用，请稍后再试'


def submission_result(submission):
    return {
        'id': submission.problem_id,
        'submission_id': submission.id,
        'status': submission.status,
        'score': submission.score,
        'comment': submission.comment,
        'stylescore': submission.stylescore,
        'implescore': submission.implescore,
    }


def queue_unavailable_response():
    return Response({'error': QUEUE_UNAVAILABLE}, status=status.HTTP_503_SERVICE_UNAVAILABLE)


class SubmissionView(CourseScopedView):
    """回答题目。路由：home/<str:coursename>/<str:assignmentname>/submit/

    选择题立即得分；简答题等待教师批改；编程题进入判题队列并返回 202，
    之后用返回的 submission_id 向 SubmissionStatusView 查询结果。
    """

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'submit'

    def post(self, request, *args, **kwargs):
        """api编号：34"""
        problem_id = request.data.get('id')
        content = request.data.get('content_answer')
        if not str(problem_id).isdecimal() or not isinstance(content, str):
            raise ValidationError({'error': 'id and content_answer are required'})
        problem = get_object_or_404(self.assignment.problems, id=problem_id)
        if self.assignment.due_date <= timezone.now():
            raise ValidationError({'error': 'assignment out due'})

        submission = Submission(user=request.user, problem=problem, content_answer=content)
        if problem.type == Problem.CHOICE:
            correct = Counter(parse_selected(content)) == Counter(parse_selected(problem.non_programming_answer))
            submission.score = problem.score if correct else 0
        elif problem.type == Problem.TEXT:
            submission.comment = 'Wait for grading'
        else:
            try:
                parse_code(content)
            except InvalidAnswer as error:
                raise ValidationError({'error': str(error)}) from None
            submission.status = Submission.PENDING

        self.save_within_limit(submission)

        if submission.status != Submission.PENDING:
            return Response(submission_result(submission))
        try:
            enqueue(judge_submission, submission.id)
        except QueueUnavailable:
            submission.status = Submission.ERROR
            submission.comment = QUEUE_UNAVAILABLE
            submission.save(update_fields=['status', 'comment'])
            return queue_unavailable_response()
        return Response(submission_result(submission), status=status.HTTP_202_ACCEPTED)

    @staticmethod
    def save_within_limit(submission):
        limit = submission.problem.response_limit
        with transaction.atomic():
            # 锁住用户这一行，避免并发提交绕过次数限制
            User.objects.select_for_update().get(pk=submission.user.pk)
            if limit is not None:
                used = Submission.objects.filter(user=submission.user, problem=submission.problem)
                if used.exclude(status=Submission.ERROR).count() >= limit:
                    raise ValidationError({'error': "You've exceeded the limit of answers"})
            submission.save()


class SubmissionStatusView(CourseScopedView):
    """查询一次提交的判题进度。

    路由：home/<str:coursename>/<str:assignmentname>/submission/<int:submission_id>/
    """

    def get(self, request, *args, **kwargs):
        """api编号：45"""
        submissions = Submission.objects.filter(problem__assignment=self.assignment)
        if not self.is_staff:
            submissions = submissions.filter(user=request.user)
        return Response(submission_result(get_object_or_404(submissions, id=kwargs['submission_id'])))


class RunCodeView(APIView):
    """预运行代码，不计分。

    POST runcode/            放入队列，返回运行 id
    GET  runcode/<uuid>/     查询结果，只能查询自己发起的运行
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = 'runcode'

    def get_throttles(self):
        # 查询结果需要轮询，只限制发起运行的频率
        return [ScopedRateThrottle()] if self.request.method == 'POST' else []

    def post(self, request, *args, **kwargs):
        """api编号：43"""
        serializer = CodeRunSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            code = parse_code(data['code'])
        except InvalidAnswer as error:
            raise ValidationError({'error': str(error)}) from None

        max_time, max_memory = settings.RUNCODE_MAX_TIME_MS, settings.RUNCODE_MAX_MEMORY_KB
        time_limit = data.get('time_limit') or max_time
        memory_limit = data.get('space_limit') or max_memory
        if time_limit > max_time or memory_limit > max_memory:
            raise ValidationError(
                {'error': f'预运行的时间限制不能超过 {max_time} ms，内存限制不能超过 {max_memory} KB'}
            )

        CodeRun.objects.filter(user=request.user, created_time__lt=timezone.now() - timedelta(hours=1)).delete()
        code_run = CodeRun.objects.create(
            user=request.user,
            request={
                'language': code.language,
                'files': code.files,
                'args': data.get('command_line_arguments') or '',
                'stdin': data.get('standard_input') or '',
                'time_limit_ms': time_limit,
                'memory_limit_kb': memory_limit,
            },
        )
        try:
            enqueue(run_code, str(code_run.id))
        except QueueUnavailable:
            code_run.delete()
            return queue_unavailable_response()
        return Response({'id': str(code_run.id), 'status': 'pending'}, status=status.HTTP_202_ACCEPTED)

    def get(self, request, run_id, *args, **kwargs):
        """api编号：46"""
        code_run = get_object_or_404(CodeRun, id=run_id, user=request.user)
        if code_run.result is None:
            return Response({'id': str(code_run.id), 'status': 'pending'})
        return Response({'id': str(code_run.id), 'status': 'done', **code_run.result})

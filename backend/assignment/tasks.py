import logging

from celery import shared_task
from kombu.exceptions import OperationalError

from .answers import CodeAnswerContent, InvalidAnswer, parse_code
from .judging import ai, grader, sandbox
from .models import CodeRun, Submission

logger = logging.getLogger(__name__)

SYSTEM_ERROR_COMMENT = '判题系统故障，本次提交不计入次数，请稍后重新提交。'
RETRY_DELAY_SECONDS = 5


class QueueUnavailable(Exception):
    """任务队列无法连接"""


def enqueue(task, *args):
    try:
        task.delay(*args)
    except OperationalError as error:
        logger.error('无法连接任务队列：%s', error)
        raise QueueUnavailable from error


def _update(submission, **values):
    for name, value in values.items():
        setattr(submission, name, value)
    submission.save(update_fields=list(values))


@shared_task(bind=True, max_retries=2)
def judge_submission(self, submission_id):
    """运行测试用例并记录得分。重复执行是安全的：已经完成的提交会直接跳过。"""
    submission = (
        Submission.objects.select_related('problem')
        .filter(id=submission_id, status__in=[Submission.PENDING, Submission.JUDGING]).first()
    )
    if submission is None:
        return
    problem = submission.problem
    _update(submission, status=Submission.JUDGING)

    try:
        code = parse_code(submission.content_answer)
        result = grader.grade(code.language, code.files, problem.codeanswer_set.order_by('id'))
    except InvalidAnswer as error:
        _update(submission, status=Submission.DONE, score=0, comment=str(error))
        return
    except Exception as error:
        logger.exception('提交 %s 判题失败', submission_id)
        if isinstance(error, sandbox.SandboxError) and self.request.retries < self.max_retries:
            raise self.retry(countdown=RETRY_DELAY_SECONDS)
        _update(submission, status=Submission.ERROR, comment=SYSTEM_ERROR_COMMENT)
        return

    needs_review = problem.allow_ai
    _update(
        submission, score=result.score, comment=result.comment,
        status=Submission.REVIEWING if needs_review else Submission.DONE,
    )
    if needs_review:
        try:
            enqueue(review_submission, submission_id)
        except QueueUnavailable:
            _finish_review(submission, 'AI 评审失败：任务队列不可用')


def _finish_review(submission, note, **scores):
    # 评审期间教师可能已经手动批改，此时不覆盖教师的评语
    submission.refresh_from_db()
    if submission.status != Submission.REVIEWING:
        return
    comment = f'{submission.comment or ""}\n\n{note}'.strip()
    _update(submission, status=Submission.DONE, comment=comment, **scores)


@shared_task
def review_submission(submission_id):
    """AI 评审。失败时参考分保持为空，不影响用例得分。"""
    submission = (
        Submission.objects.select_related('problem__selected_key')
        .filter(id=submission_id, status=Submission.REVIEWING).first()
    )
    if submission is None:
        return
    try:
        review = ai.review(submission.problem, parse_code(submission.content_answer))
    except (ai.AIReviewError, InvalidAnswer) as error:
        _finish_review(submission, f'AI 评审失败：{error}')
        return
    except Exception:
        logger.exception('提交 %s 的 AI 评审失败', submission_id)
        _finish_review(submission, 'AI 评审失败：系统错误')
        return
    _finish_review(
        submission,
        f'AI 参考评价（不计入得分）\n代码风格分: {review.style}\n代码实现分: {review.implementation}\n{review.comment}',
        stylescore=review.style, implescore=review.implementation,
    )


def _failed_run(output):
    return {'return_value': None, 'output': output, 'run_time': None, 'run_space': None}


@shared_task
def run_code(run_id):
    """执行一次预运行。"""
    code_run = CodeRun.objects.filter(id=run_id, result__isnull=True).first()
    if code_run is None:
        return
    request = code_run.request
    code = CodeAnswerContent(request['language'], request['files'])
    try:
        compiled = sandbox.compile_code(code.language, code.files)
        if not compiled.ok:
            result = _failed_run(f'Compile Error\n{compiled.message}')
        else:
            run = sandbox.run_program(
                code.language, compiled.artifacts, request['args'], request['stdin'],
                request['time_limit_ms'], request['memory_limit_kb'],
            )
            verdict = grader.execution_verdict(run)
            parts = [run.stdout, run.stderr, f'[{verdict}]' if verdict else '']
            result = {
                'return_value': run.exit_code if not run.signal else -run.signal,
                'output': '\n'.join(part for part in parts if part),
                'run_time': f'{run.cpu_ms} ms',
                'run_space': f'{run.max_rss_kb} KB',
            }
    except Exception:
        logger.exception('预运行 %s 失败', run_id)
        result = _failed_run('判题系统故障，请稍后重试。')
    code_run.result = result
    code_run.save(update_fields=['result'])

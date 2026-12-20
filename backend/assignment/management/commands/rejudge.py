from django.core.management.base import BaseCommand, CommandError

from assignment.models import Problem, Submission
from assignment.tasks import QueueUnavailable, enqueue, judge_submission


class Command(BaseCommand):
    help = '重新判题。会覆盖这些提交现有的得分和评语，包括教师手动批改的内容。'

    def add_arguments(self, parser):
        parser.add_argument('submission_ids', nargs='*', type=int)
        parser.add_argument(
            '--unfinished', action='store_true',
            help='重新排队所有未完成或系统故障的提交，用于 worker 或队列故障恢复之后',
        )

    def handle(self, *args, submission_ids, unfinished, **options):
        if bool(submission_ids) == unfinished:
            raise CommandError('请指定提交 id，或使用 --unfinished')
        submissions = Submission.objects.filter(problem__type=Problem.PROGRAMMING)
        if unfinished:
            submissions = submissions.filter(status__in=[*Submission.UNFINISHED, Submission.ERROR])
        else:
            submissions = submissions.filter(id__in=submission_ids)

        ids = list(submissions.order_by('id').values_list('id', flat=True))
        Submission.objects.filter(id__in=ids).update(
            status=Submission.PENDING, score=None, comment=None, stylescore=None, implescore=None,
        )
        try:
            for submission_id in ids:
                enqueue(judge_submission, submission_id)
        except QueueUnavailable as error:
            raise CommandError('无法连接任务队列，恢复后请用 --unfinished 重新执行') from error
        self.stdout.write(self.style.SUCCESS(f'已重新排队 {len(ids)} 个提交'))

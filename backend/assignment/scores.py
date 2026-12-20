"""成绩汇总。每题取最高分，一次查询取回所有需要的数据。"""
from django.db.models import Max

from .models import Submission


def best_scores(problem_ids, user_ids):
    """返回 {(user_id, problem_id): 最高分}。

    没有提交过的组合不在结果中；提交过但尚未评分的值为 None。
    """
    rows = (
        Submission.objects.filter(problem_id__in=list(problem_ids), user_id__in=list(user_ids))
        .order_by().values('user_id', 'problem_id').annotate(best=Max('score'))
    )
    return {(row['user_id'], row['problem_id']): row['best'] for row in rows}


def total_score(scores, user_id, problem_ids):
    return sum(scores.get((user_id, problem_id)) or 0 for problem_id in problem_ids)

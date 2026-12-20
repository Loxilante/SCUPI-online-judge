"""用户角色。角色由用户所在的 Group 决定，每次请求实时读取，不缓存在会话或 token 中。"""

ADMINISTRATOR = 'administrator'
TEACHER = 'teacher'
STUDENT = 'student'
ROLES = (ADMINISTRATOR, TEACHER, STUDENT)


def get_role(user):
    """返回用户的角色。不属于任何角色组的用户按权限最低的学生处理。"""
    if not hasattr(user, '_oj_role'):
        groups = set(user.groups.filter(name__in=ROLES).values_list('name', flat=True))
        user._oj_role = next((role for role in ROLES if role in groups), STUDENT)
    return user._oj_role


def is_administrator(user):
    return get_role(user) == ADMINISTRATOR


def is_staff_member(user):
    """教师或管理员"""
    return get_role(user) in (ADMINISTRATOR, TEACHER)

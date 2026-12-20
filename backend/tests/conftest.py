import json
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from assignment.judging import sandbox
from assignment.models import Assignment, CodeAnswer, Problem
from course.models import Course

PASSWORD = 'correct horse battery'


@pytest.fixture(autouse=True)
def reset_throttling():
    cache.clear()


def make_user(username, role):
    user = User.objects.create_user(username=username, password=PASSWORD, first_name=f'{username}-name')
    user.groups.add(Group.objects.get_or_create(name=role)[0])
    return user


def login(username, password=PASSWORD):
    """通过真实的登录接口取得 token，而不是绕过认证。"""
    client = APIClient()
    response = client.post('/login/', {'username': username, 'password': password}, format='json')
    assert response.status_code == 200, response.content
    client.tokens = response.json()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {client.tokens['access']}")
    return client


def make_assignment(course, name='hw1', days=1):
    return Assignment.objects.create(
        course=course, name=name, description='d', due_date=timezone.now() + timedelta(days=days),
    )


def make_problem(assignment, type='programming', **values):
    values = {'title': 't', 'content_problem': json.dumps({'stem': '两数之和', 'items': []}), 'score': 10, **values}
    return Problem.objects.create(assignment=assignment, type=type, **values)


def code(language='cpp', **files):
    files = {name.replace('_', '.'): content for name, content in files.items()} or {'main.cpp': 'int main(){}'}
    return json.dumps({
        'language': language,
        'files': [{'name': name, 'content': content} for name, content in files.items()],
    })


@pytest.fixture
def world(db):
    """两门互不相干的课程，各有一名教师和一名学生。"""
    users = {
        'admin': make_user('admin', 'administrator'),
        'teacher_a': make_user('teacher_a', 'teacher'),
        'teacher_b': make_user('teacher_b', 'teacher'),
        'student_a': make_user('student_a', 'student'),
        'student_a2': make_user('student_a2', 'student'),
        'student_b': make_user('student_b', 'student'),
    }
    course_a, course_b = Course.objects.create(name='算法 A'), Course.objects.create(name='course-b')
    course_a.members.set([users['teacher_a'], users['student_a'], users['student_a2']])
    course_b.members.set([users['teacher_b'], users['student_b']])
    # 两门课的作业同名，用来检查是否会串课
    hw_a, hw_b = make_assignment(course_a), make_assignment(course_b)
    problem_a, problem_b = make_problem(hw_a), make_problem(hw_b)
    for problem in (problem_a, problem_b):
        CodeAnswer.objects.create(problem=problem, standard_input='1 2', standard_output='3\n', score=4)
        CodeAnswer.objects.create(problem=problem, standard_input='2 2', standard_output='4\n', score=6)
    return SimpleNamespace(
        **users, course_a=course_a, course_b=course_b, hw_a=hw_a, hw_b=hw_b,
        problem_a=problem_a, problem_b=problem_b,
        url_a='/home/算法 A/hw1/', url_b='/home/course-b/hw1/',
    )


class FakeSandbox:
    """替代 Docker。program 接收 stdin，返回 stdout 或要覆盖的 RunResult 字段。"""

    def __init__(self):
        self.compiled = []
        self.runs = []
        self.compile_result = sandbox.CompileResult(True, '', {'main': ''})
        self.program = lambda stdin: str(sum(int(part) for part in stdin.split()))
        self.failures = 0

    def compile_code(self, language, files):
        if self.failures:
            self.failures -= 1
            raise sandbox.SandboxError('docker is down')
        self.compiled.append((language, files))
        return self.compile_result

    def run_program(self, language, artifacts, args, stdin, time_limit_ms, memory_limit_kb):
        self.runs.append((args, stdin, time_limit_ms, memory_limit_kb))
        output = self.program(stdin)
        return run_result(**(output if isinstance(output, dict) else {'stdout': output}))


def run_result(**values):
    return sandbox.RunResult(**{
        'exit_code': 0, 'signal': 0, 'timed_out': False, 'cpu_ms': 5, 'wall_ms': 6, 'max_rss_kb': 3500,
        'output_truncated': False, 'stdout': '', 'stderr': '', 'time_limit_ms': 1000,
        'memory_limit_kb': 16384, **values,
    })


@pytest.fixture
def fake_sandbox(monkeypatch):
    fake = FakeSandbox()
    monkeypatch.setattr(sandbox, 'compile_code', fake.compile_code)
    monkeypatch.setattr(sandbox, 'run_program', fake.run_program)
    return fake

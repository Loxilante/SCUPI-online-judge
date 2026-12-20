import json
import subprocess
from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone
from kombu.exceptions import OperationalError

from assignment import tasks
from assignment.answers import InvalidAnswer, parse_code, parse_selected, parse_stem
from assignment.judging import grader, sandbox
from assignment.models import Assignment, CodeRun, Submission

from .conftest import code, login, make_problem, run_result

# ---------- 提交内容的解析 ----------


@pytest.mark.parametrize('name', [
    '../evil.cpp', '..\\evil.cpp', '/etc/cron.d/x.cpp', 'C:\\x.cpp', 'a/b.cpp', '.hidden.cpp', '-o.cpp',
    '', 'a\x00.cpp', 'a\n.cpp', 'x' * 100 + '.cpp', 'main.py', 'main', 'main.java', 'main.cpp ',
])
@pytest.mark.parametrize('legacy', [False, True])
def test_unsafe_file_names_are_rejected(name, legacy):
    raw = f'<-&cpp&-><-&{name}&-><-&int main(){{}}&->' if legacy else json.dumps(
        {'language': 'cpp', 'files': [{'name': name, 'content': 'int main(){}'}]})
    with pytest.raises(InvalidAnswer):
        parse_code(raw)


def test_both_formats_are_understood():
    parsed = parse_code('<-&cpp&-><-&main.cpp&-><-&#include "a.h"\nint main(){}&-><-&a.h&-><-&int f();&->')
    assert parsed.language == 'cpp'
    assert parsed.files == {'main.cpp': '#include "a.h"\nint main(){}', 'a.h': 'int f();'}
    # 旧分隔符出现在代码里不再影响新格式
    content = 'auto s = "<-&java&->";'
    assert parse_code(code(main_cpp=content)).files == {'main.cpp': content}
    assert parse_code(code('java', **{'主类_java': 'x'})).files == {'主类.java': 'x'}


@pytest.mark.parametrize('raw', [
    '', 'hello', '{', '{}', '[]', '{"files": 1}', '{"files": [1], "language": "cpp"}', '<-&cpp&->',
    '<-&cpp&-><-&main.cpp&->', code('python', main_py='x'), json.dumps({'language': 'cpp', 'files': []}),
    json.dumps({'language': ['cpp'], 'files': [{'name': 'a.cpp', 'content': ''}]}),
    json.dumps({'language': 'cpp', 'files': [{'name': 'a.cpp', 'content': ''}] * 2}),
    json.dumps({'language': 'cpp', 'files': [{'name': 'a.cpp', 'content': None}]}),
    json.dumps({'language': 'cpp', 'files': [{'name': f'{i}.cpp', 'content': ''} for i in range(11)]}),
    code(main_cpp='x' * (256 * 1024 + 1)),
])
def test_malformed_code_is_rejected(raw):
    with pytest.raises(InvalidAnswer):
        parse_code(raw)


def test_choice_and_stem_formats():
    assert parse_selected('<-&A&->|<-&incorrect&->|<-&C|d&->') == ['a', 'c|d']
    assert parse_selected('{"answers": ["A", null, "C|d"]}') == ['a', 'c|d']
    assert parse_selected(None) == []
    assert parse_stem('<-&^stem 题干 stem$选项&->') == '题干'
    assert parse_stem('{"stem": "题干", "items": []}') == '题干'
    assert parse_stem('纯文本') == '纯文本'


# ---------- 判定 ----------


@pytest.mark.parametrize('values, expected', [
    ({}, None),
    ({'exit_code': 1}, grader.RUNTIME_ERROR),
    ({'signal': 11, 'exit_code': -1}, grader.RUNTIME_ERROR),
    ({'timed_out': True, 'signal': 9}, grader.TIME_LIMIT),
    ({'cpu_ms': 1001}, grader.TIME_LIMIT),
    ({'signal': 24}, grader.TIME_LIMIT),
    ({'signal': 9}, grader.MEMORY_LIMIT),
    ({'max_rss_kb': 16385}, grader.MEMORY_LIMIT),
    ({'output_truncated': True, 'signal': 25}, grader.OUTPUT_LIMIT),
])
def test_execution_verdict(values, expected):
    assert grader.execution_verdict(run_result(**values)) == expected


def submit(world, client, content=None):
    body = {'id': world.problem_a.id, 'content_answer': content or code()}
    return client.post(f'{world.url_a}submit/', body, format='json')


def result_of(world, client, response):
    return client.get(f"{world.url_a}submission/{response.json()['submission_id']}/").json()


def test_programming_submission(world, fake_sandbox):
    client = login('student_a')
    response = submit(world, client, code(main_cpp='int main(){}', a_h=''))
    assert response.status_code == 202
    assert response.json()['status'] == 'pending'
    result = result_of(world, client, response)
    assert (result['status'], result['score']) == ('done', 10)
    assert result['comment'].count('Accepted') == 2
    assert len(fake_sandbox.compiled) == 1 and len(fake_sandbox.runs) == 2

    # 别人看不到，教师可以看到
    path = f"{world.url_a}submission/{result['submission_id']}/"
    assert login('student_a2').get(path).status_code == 404
    assert login('teacher_a').get(path).status_code == 200


def test_partial_score_and_feedback_does_not_leak_output(world, fake_sandbox):
    fake_sandbox.program = lambda stdin: '3\r\n' if stdin == '1 2' else {
        'exit_code': 1, 'stdout': f'input was {stdin}', 'stderr': stdin}
    client = login('student_a')
    result = result_of(world, client, submit(world, client))
    assert result['score'] == 4
    assert 'Runtime Error (exit code 1)' in result['comment']
    assert '2 2' not in result['comment']


def test_wrong_answer_and_compile_error(world, fake_sandbox):
    client = login('student_a')
    fake_sandbox.program = lambda stdin: '0'
    result = result_of(world, client, submit(world, client))
    assert result['score'] == 0 and 'Wrong Answer' in result['comment']

    fake_sandbox.compile_result = sandbox.CompileResult(False, 'main.cpp:1: error: oops')
    result = result_of(world, client, submit(world, client))
    assert (result['status'], result['score']) == ('done', 0)
    assert 'main.cpp:1: error: oops' in result['comment']


def test_invalid_submissions_never_reach_the_sandbox(world, fake_sandbox):
    client = login('student_a')
    for content in (code(**{'../x_cpp': ''}), code('python', main_py='')):
        response = submit(world, client, content)
        assert response.status_code == 400 and response.json()['error']
    assert client.post(f'{world.url_a}submit/', {'id': 'x'}, format='json').status_code == 400
    Assignment.objects.update(due_date=timezone.now() - timedelta(seconds=1))
    assert submit(world, client).status_code == 400
    assert not fake_sandbox.compiled and not Submission.objects.exists()


def test_temporary_sandbox_failure_is_retried(world, fake_sandbox):
    fake_sandbox.failures = 1
    client = login('student_a')
    assert result_of(world, client, submit(world, client))['score'] == 10


def test_system_errors_do_not_consume_attempts(world, fake_sandbox):
    world.problem_a.response_limit = 1
    world.problem_a.save()
    fake_sandbox.failures = 3
    client = login('student_a')
    result = result_of(world, client, submit(world, client))
    assert (result['status'], result['score']) == ('error', None)

    assert submit(world, client).status_code == 202
    response = submit(world, client)
    assert response.status_code == 400 and 'limit' in response.json()['error']


def test_queue_outage_is_reported(world, fake_sandbox, monkeypatch):
    def broken(*args):
        raise OperationalError('redis is down')

    client = login('student_a')
    monkeypatch.setattr(tasks.judge_submission, 'delay', broken)
    monkeypatch.setattr(tasks.run_code, 'delay', broken)
    assert submit(world, client).status_code == 503
    assert Submission.objects.get().status == Submission.ERROR
    assert client.post('/runcode/', {'code': code()}, format='json').status_code == 503
    assert not CodeRun.objects.exists()

    with pytest.raises(CommandError):
        call_command('rejudge', unfinished=True)
    assert Submission.objects.get().status == Submission.PENDING
    monkeypatch.undo()


def test_rejudge_unfinished(world, fake_sandbox):
    stuck = Submission.objects.create(
        user=world.student_a, problem=world.problem_a, content_answer=code(), status=Submission.JUDGING)
    done = Submission.objects.create(
        user=world.student_a, problem=world.problem_a, content_answer=code(), score=1)
    call_command('rejudge', unfinished=True, stdout=StringIO())
    stuck.refresh_from_db()
    done.refresh_from_db()
    assert (stuck.status, stuck.score, done.score) == (Submission.DONE, 10, 1)
    with pytest.raises(CommandError):
        call_command('rejudge')


def test_finished_submission_is_not_judged_twice(world, fake_sandbox):
    submission = Submission.objects.create(
        user=world.student_a, problem=world.problem_a, content_answer=code(), score=7)
    tasks.judge_submission(submission.id)
    submission.refresh_from_db()
    assert submission.score == 7 and not fake_sandbox.compiled


def test_choice_and_text_submissions(world):
    choice = make_problem(world.hw_a, 'choice', non_programming_answer='<-&A&->|<-&incorrect&->|<-&C&->', score=5)
    text = make_problem(world.hw_a, 'text')
    client = login('student_a')

    def answer(problem, content):
        return client.post(f'{world.url_a}submit/', {'id': problem.id, 'content_answer': content}, format='json')

    assert answer(choice, '{"answers": ["a", null, "c"]}').json()['score'] == 5
    assert answer(choice, '<-&c&-><-&a&->').json()['score'] == 5
    assert answer(choice, '{"answers": ["A", "B", "C"]}').json()['score'] == 0
    assert answer(choice, '{"answers": [null, null, null]}').json()['score'] == 0
    response = answer(text, '{"answers": ["床前明月光"]}')
    assert response.status_code == 200 and response.json()['score'] is None


# ---------- 预运行 ----------


def test_run_code(world, fake_sandbox):
    client = login('student_a')
    body = {'code': code(), 'standard_input': '20 22', 'time_limit': 1000, 'space_limit': 65536,
            'command_line_arguments': 'a b'}
    started = client.post('/runcode/', body, format='json')
    assert started.status_code == 202
    path = f"/runcode/{started.json()['id']}/"
    result = client.get(path).json()
    assert (result['status'], result['output'], result['return_value']) == ('done', '42', 0)
    assert fake_sandbox.runs == [('a b', '20 22', 1000, 65536)]
    assert login('student_a2').get(path).status_code == 404

    for bad in ({'time_limit': 100000}, {'space_limit': 10**7}, {'time_limit': 'x'}, {'code': 'x'},
                {'code': code(**{'../x_cpp': ''})}):
        assert client.post('/runcode/', {**body, **bad}, format='json').status_code == 400, bad


def test_run_code_reports_sandbox_failure(world, fake_sandbox):
    fake_sandbox.failures = 1
    client = login('student_a')
    run_id = client.post('/runcode/', {'code': code()}, format='json').json()['id']
    result = client.get(f'/runcode/{run_id}/').json()
    assert result['status'] == 'done' and '故障' in result['output']


def test_run_code_is_throttled(world, fake_sandbox):
    client = login('student_a')
    codes = [client.post('/runcode/', {'code': code()}, format='json').status_code for _ in range(31)]
    assert codes[:30] == [202] * 30 and codes[30] == 429


# ---------- 沙箱调用 ----------


def test_docker_command_isolates_the_container(settings):
    command = ' '.join(sandbox._docker_command('name', 128))
    for option in ('--rm', '--network none', '--read-only', '--memory 128m', '--memory-swap 128m', '--cpus 1',
                   '--pids-limit', '--cap-drop ALL', '--security-opt no-new-privileges'):
        assert option in command
    for forbidden in ('--volume', ' -v ', '--mount', '--privileged', '--publish', ' -p ', '--init', 'docker.sock'):
        assert forbidden not in command


def test_hung_container_is_killed(monkeypatch):
    calls = []

    def run(command, **options):
        calls.append(command)
        if command[1] == 'run':
            raise subprocess.TimeoutExpired(command, 1)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, 'run', run)
    with pytest.raises(sandbox.SandboxError):
        sandbox.compile_code('cpp', {'main.cpp': ''})
    name = calls[0][calls[0].index('--name') + 1]
    assert calls[1] == ['docker', 'kill', name]


@pytest.mark.parametrize('returncode, stdout', [(125, b''), (0, b'not json')])
def test_docker_failures_are_system_errors(monkeypatch, returncode, stdout):
    monkeypatch.setattr(subprocess, 'run', lambda command, **options: subprocess.CompletedProcess(
        command, returncode, stdout, b'boom'))
    with pytest.raises(sandbox.SandboxError):
        sandbox.compile_code('cpp', {'main.cpp': ''})


def test_run_request(monkeypatch):
    requests = []

    def invoke(request, memory_mb, timeout):
        requests.append((request, memory_mb))
        values = vars(run_result()).copy()
        del values['time_limit_ms'], values['memory_limit_kb']
        return values

    monkeypatch.setattr(sandbox, '_invoke', invoke)
    result = sandbox.run_program('cpp', {}, '-n "a b"', '1', 500, 1000)
    request, memory_mb = requests[0]
    # 过低的内存限制抬高到运行时本身需要的值
    assert result.memory_limit_kb == request['memory_limit_kb'] == 16384
    assert memory_mb > 16 and request['args'] == ['-n', 'a b'] and request['wall_limit_ms'] > 500
    assert sandbox.split_arguments("it's") == ["it's"]

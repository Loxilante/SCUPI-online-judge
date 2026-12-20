import io
import json
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image as PillowImage

from assignment.models import APIKey, Assignment, CodeAnswer, Image, Problem, Submission

from .conftest import PASSWORD, code, login, make_assignment, make_problem, make_user


def png():
    stream = io.BytesIO()
    PillowImage.new('RGB', (2, 2)).save(stream, 'PNG')
    return SimpleUploadedFile('a.png', stream.getvalue(), 'image/png')


def test_teacher_cannot_reach_another_course_through_a_problem_id(world, settings, tmp_path):
    """URL 中是自己的课程，problem_id 却属于别的课程。"""
    settings.MEDIA_ROOT = tmp_path
    image = Image.objects.create(problem=world.problem_b, name='x', image='images/x.png')
    submission = Submission.objects.create(user=world.student_b, problem=world.problem_b, content_answer='', score=1)
    teacher = login('teacher_a')
    foreign, url = world.problem_b.id, world.url_a

    assert teacher.get(f'{url}ai/{foreign}/').status_code == 404
    assert teacher.put(f'{url}ai/{foreign}/', {'sample': 'hacked'}, format='json').status_code == 404
    assert teacher.delete(f'{url}ai/{foreign}/').status_code == 404
    assert teacher.get(f'{url}image/{foreign}/').status_code == 404
    assert teacher.delete(f'{url}image/{foreign}/', {'image_id': [image.id]}, format='json').status_code == 404
    assert teacher.delete(f'{url}image/{world.problem_a.id}/', {'image_id': [image.id]},
                          format='json').status_code == 404
    assert teacher.get(f'{url}programming/{foreign}/').status_code == 404
    assert teacher.put(url, [{'id': foreign, 'title': 'hacked'}], format='json').status_code == 404
    assert teacher.delete(url, {'delete_id': [foreign]}, format='json').status_code == 404
    assert teacher.get(f'{url}{foreign}/all/').status_code == 404
    grade = {'submission_id': submission.id, 'score': 99, 'comment': ''}
    assert teacher.put(f'{url}{foreign}/', grade, format='json').status_code == 404
    assert teacher.put(f'{url}{world.problem_a.id}/', grade, format='json').status_code == 404
    assert teacher.get(f'{url}submission/{submission.id}/').status_code == 404

    world.problem_b.refresh_from_db()
    submission.refresh_from_db()
    assert (world.problem_b.title, world.problem_b.sample, submission.score) == ('t', None, 1)
    assert Image.objects.filter(id=image.id).exists()


def test_uploaded_image_belongs_to_the_problem_in_the_url(world, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    body = {'image': png(), 'name': 'a.png', 'problem': world.problem_b.id}
    url = f'{world.url_a}image/{world.problem_a.id}/'
    assert login('teacher_a').post(url, body, format='multipart').status_code == 200
    image = Image.objects.get()
    assert image.problem == world.problem_a
    assert login('student_a').get(url).json()[0]['image'].startswith('/media/images/')
    assert login('student_a').post(url, body, format='multipart').status_code == 403
    assert login('teacher_a').delete(url, {'image_id': [image.id]}, format='json').status_code == 204
    assert not list((tmp_path / 'images').iterdir())


def test_submitting_to_a_same_named_assignment_in_another_course(world, fake_sandbox):
    body = {'id': world.problem_b.id, 'content_answer': code()}
    assert login('student_a').post(f'{world.url_a}submit/', body, format='json').status_code == 404
    assert login('student_a').post(f'{world.url_b}submit/', body, format='json').status_code == 403
    assert not Submission.objects.exists()


def test_students_cannot_use_staff_operations(world):
    student, url, problem = login('student_a'), world.url_a, world.problem_a.id
    calls = [
        ('post', '/home/算法 A/'), ('put', '/home/算法 A/'), ('delete', '/home/算法 A/'),
        ('post', url), ('put', url), ('delete', url),
        ('get', f'{url}programming/{problem}/'), ('post', f'{url}programming/{problem}/'),
        ('get', f'{url}ai/{problem}/'), ('put', f'{url}ai/{problem}/'),
        ('put', f'{url}{problem}/'), ('delete', f'{url}{problem}/'), ('get', f'{url}{problem}/all/'),
        ('get', f'{url}getstuscore/all/'), ('get', f'{url}getstuscore/student_a2/'),
        ('get', f'{url}getscore/student_a2/'), ('get', f'{url}{problem}/student_a2/'),
        ('get', '/home/user/apikeys/'),
    ]
    for method, path in calls:
        assert getattr(student, method)(path, format='json').status_code == 403, (method, path)


def test_assignment_crud(world):
    teacher = login('teacher_a')
    body = {'name': 'hw2', 'description': 'd', 'due_date': (timezone.now() + timedelta(days=1)).isoformat()}
    assert teacher.post('/home/算法 A/', body, format='json').status_code == 201
    assert teacher.post('/home/算法 A/', body, format='json').status_code == 400
    assert teacher.post('/home/算法 A/', {**body, 'name': 'a/b'}, format='json').status_code == 400
    assert teacher.post('/home/算法 A/', {**body, 'name': 'member'}, format='json').status_code == 400
    assert teacher.put('/home/算法 A/', {**body, 'description': 'new'}, format='json').json()['description'] == 'new'
    assert teacher.delete('/home/算法 A/', {'name': 'hw2'}, format='json').status_code == 204
    assert Assignment.objects.filter(course=world.course_a).count() == 1


def test_answers_are_hidden_until_the_deadline(world):
    secret = make_problem(world.hw_a, 'choice', non_programming_answer='{"answers": ["A"]}', sample='s')
    path = f'{world.url_a}?problem_id={secret.id}'
    student = login('student_a')
    visible = student.get(path).json()[0]
    assert 'non_programming_answer' not in visible and 'sample' not in visible
    assert login('teacher_a').get(path).json()[0]['non_programming_answer']
    Assignment.objects.filter(id=world.hw_a.id).update(due_date=timezone.now() - timedelta(minutes=1))
    assert student.get(path).json()[0]['non_programming_answer']


def test_deleting_several_cases_deletes_all_of_them(world):
    url = f'{world.url_a}programming/{world.problem_a.id}/'
    teacher = login('teacher_a')
    ids = [row['id'] for row in teacher.get(url).json()]
    assert len(ids) == 2
    foreign = world.problem_b.codeanswer_set.first().id
    assert teacher.delete(url, {'delete_id': [ids[0], foreign]}, format='json').status_code == 404
    assert CodeAnswer.objects.filter(id__in=ids).count() == 2
    assert teacher.delete(url, {'delete_id': ids}, format='json').status_code == 204
    assert not CodeAnswer.objects.filter(id__in=ids).exists()
    assert teacher.delete(url, {}, format='json').status_code == 400


def test_case_values_keep_whitespace_and_invalid_update_changes_nothing(world):
    url = f'{world.url_a}programming/{world.problem_a.id}/'
    teacher = login('teacher_a')
    case = {'standard_input': ' 1\n\n', 'standard_output': '1\n', 'score': '5', 'time_limit': '1000',
            'space_limit': '65536', 'command_line_arguments': ''}
    created = teacher.post(url, [case], format='json')
    assert created.status_code == 201 and created.json()[0]['standard_input'] == ' 1\n\n'

    first, second = teacher.get(url).json()[:2]
    changes = [{'id': first['id'], 'score': 50}, {'id': second['id'], 'score': 'bad'}]
    assert teacher.put(url, changes, format='json').status_code == 400
    assert teacher.get(url).json()[0]['score'] == first['score']


def test_api_keys_are_encrypted_masked_and_private(world):
    teacher = login('teacher_a')
    body = {'name': 'k', 'platform': 'DeepSeek', 'api_key': 'sk-1234567890abcdefgh'}
    created = teacher.post('/home/user/apikeys/', body, format='json').json()
    assert 'api_key' not in created and created['key_display'] == 'sk-12...efgh'

    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute('SELECT api_key FROM assignment_apikey')
        stored = cursor.fetchone()[0]
    assert body['api_key'] not in stored
    assert APIKey.objects.get().api_key == body['api_key']

    path = f"/home/user/apikeys/{created['id']}/"
    assert login('teacher_b').get(path).status_code == 404
    assert teacher.put(path, {'name': 'n', 'password': 'wrong'}, format='json').status_code == 403
    assert teacher.delete(path, {}, format='json').status_code == 400
    assert teacher.put(path, {'name': 'n', 'password': PASSWORD}, format='json').status_code == 200
    assert APIKey.objects.get().api_key == body['api_key']
    assert teacher.delete(path, {'password': PASSWORD}, format='json').status_code == 204


def test_only_own_api_key_can_be_selected(world):
    co_teacher = make_user('teacher_a2', 'teacher')
    world.course_a.members.add(co_teacher)
    key = APIKey.objects.create(user=world.teacher_a, name='k', platform='Claude', api_key='secret')
    change = [{'id': world.problem_a.id, 'selected_key': key.id, 'title': 'new'}]
    assert login('teacher_a2').put(world.url_a, change, format='json').status_code == 403
    assert login('teacher_a').put(world.url_a, change, format='json').status_code == 200
    # 题目已经选用该 Key 后，同课程的其他教师仍可编辑题目
    assert login('teacher_a2').put(world.url_a, change, format='json').status_code == 200
    new = [{'title': 't', 'content_problem': 'c', 'score': 1, 'type': 'text', 'selected_key': key.id}]
    assert login('teacher_a2').post(world.url_a, new, format='json').status_code == 403


def test_scores_use_the_best_submission(world):
    text = make_problem(world.hw_a, 'text', score=5)
    for score in (3, 9, None, 7):
        Submission.objects.create(user=world.student_a, problem=world.problem_a, content_answer='', score=score)
    Submission.objects.create(user=world.student_a, problem=text, content_answer='')
    student, teacher, url = login('student_a'), login('teacher_a'), world.url_a

    row = student.get('/home/算法 A/').json()[0]
    assert (row['sum_score'], row['score_get']) == (15, 9)
    assert [problem['score_get'] for problem in student.get(url).json()] == [9, 0]
    assert student.get(f'{url}getscore/').json() == {'sumscore': 15}
    assert [item['score'] for item in student.get(f'{url}getscore/student_a/').json()] == [9, None]
    assert student.get(f'{url}getstuscore/student_a/').json()['score'] == 9
    everyone = {item['username']: item['score'] for item in teacher.get(f'{url}getstuscore/all/').json()}
    assert everyone == {'teacher_a': 0, 'student_a': 9, 'student_a2': 0}


def test_latest_submission_of_every_member(world):
    for score in (9, 3):
        Submission.objects.create(
            user=world.student_a, problem=world.problem_a, content_answer='', score=score, stylescore=80,
        )
    rows = login('teacher_a').get(f'{world.url_a}{world.problem_a.id}/all/').json()
    by_name = {row['username']: row for row in rows}
    assert by_name['student_a']['score'] == 3 and by_name['student_a']['stylescore'] == 80
    assert by_name['student_a2']['id'] is None
    assert len(login('student_a').get(f'{world.url_a}{world.problem_a.id}/student_a/').json()) == 2


@pytest.mark.parametrize('path', ['/home/算法 A/', '{url}', '{url}getstuscore/all/', '{url}{problem}/all/'])
def test_query_count_does_not_grow_with_data(world, path, django_assert_max_num_queries):
    for number in range(8):
        student = make_user(f'extra{number}', 'student')
        world.course_a.members.add(student)
        problem = make_problem(world.hw_a)
        make_problem(make_assignment(world.course_a, f'extra{number}'))
        Submission.objects.create(user=student, problem=problem, content_answer='', score=1)
    client = login('teacher_a')
    with django_assert_max_num_queries(8):
        response = client.get(path.format(url=world.url_a, problem=world.problem_a.id))
    assert response.status_code == 200


def test_grading(world):
    submission = Submission.objects.create(
        user=world.student_a, problem=world.problem_a, content_answer='', status=Submission.PENDING,
    )
    url, teacher = f'{world.url_a}{world.problem_a.id}/', login('teacher_a')
    body = {'submission_id': submission.id, 'score': '8', 'comment': 'ok', 'stylescore': 70}
    assert teacher.put(url, body, format='json').status_code == 409
    Submission.objects.update(status=Submission.DONE)
    for bad in ({'score': ''}, {'score': -1}, {'stylescore': 101}, {'submission_id': 'x'}):
        assert teacher.put(url, {**body, **bad}, format='json').status_code == 400, bad
    assert teacher.put(url, body, format='json').status_code == 200
    submission.refresh_from_db()
    assert (submission.score, submission.comment, submission.stylescore) == (8, 'ok', 70)
    assert teacher.delete(url, {'delete_id': [submission.id]}, format='json').status_code == 204


def test_problem_crud(world):
    teacher = login('teacher_a')
    new = {'title': 'n', 'content_problem': json.dumps({'stem': 's', 'items': []}), 'score': 5, 'type': 'text'}
    created = teacher.post(world.url_a, [new], format='json')
    assert created.status_code == 201
    problem_id = created.json()[0]['id']
    assert teacher.post(world.url_a, new, format='json').status_code == 400
    assert teacher.delete(world.url_a, {'delete_id': [problem_id]}, format='json').status_code == 204
    assert not Problem.objects.filter(id=problem_id).exists()

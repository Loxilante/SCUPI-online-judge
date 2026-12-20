import pytest

from course.models import Course, MessageRead

from .conftest import login


def test_only_members_and_administrators_see_a_course(world):
    assert login('student_a').get('/home/').json() == [{'course_name': '算法 A'}]
    assert len(login('admin').get('/home/').json()) == 2
    assert login('student_b').get('/home/算法 A/').status_code == 403
    assert login('student_b').get('/home/算法 A/member/').status_code == 403
    assert login('admin').get('/home/算法 A/').status_code == 200
    assert login('admin').get('/home/nope/').status_code == 404


def test_course_management(world):
    admin, teacher = login('admin'), login('teacher_a')
    body = {'course_name': 'new', 'students_list': ['student_a', 'teacher_a']}
    assert teacher.post('/home/', body, format='json').status_code == 403
    assert admin.post('/home/', body, format='json').status_code == 200
    assert admin.post('/home/', body, format='json').status_code == 400

    unknown = {'course_name': 'other', 'students_list': ['nobody']}
    assert admin.post('/home/', unknown, format='json').status_code == 400
    assert not Course.objects.filter(name='other').exists()

    body['students_list'] = ['student_b']
    assert teacher.put('/home/new/member/', body, format='json').status_code == 403
    assert admin.put('/home/new/member/', body, format='json').status_code == 200
    assert [row['username'] for row in admin.get('/home/new/member/').json()] == ['student_b']

    assert teacher.delete('/home/', {'course_name': 'new'}, format='json').status_code == 403
    assert admin.delete('/home/', {'course_name': 'new'}, format='json').status_code == 200
    assert admin.delete('/home/', {'course_name': 'new'}, format='json').status_code == 400


@pytest.mark.parametrize('name', ['user', 'teacher', 'Student', 'a/b', '..', 'a\\b'])
def test_course_names_that_break_urls_are_rejected(world, name):
    body = {'course_name': name, 'students_list': []}
    assert login('admin').post('/home/', body, format='json').status_code == 400


def test_role_names_are_not_courses(world):
    # 旧版本用同一个 Group 表示角色和课程，学生可以把 student 组当作课程访问
    assert login('student_a').get('/home/student/').status_code == 404
    assert login('teacher_a').get('/home/teacher/').status_code == 404


def test_messages(world):
    teacher = login('teacher_a')
    base = {'level': 'ordinary', 'title': 't', 'content': 'c'}
    assert teacher.post('/message/', {**base, 'receiver': ['student_a']}, format='json').status_code == 200
    assert teacher.post('/message/', {**base, 'receive_group': ['算法 A', 'teacher']}, format='json').status_code == 200
    # teacher_a 同时属于两个组，也只收到一份
    assert MessageRead.objects.filter(user=world.teacher_a).count() == 1
    assert teacher.post('/message/', {**base, 'receiver': ['nobody']}, format='json').status_code == 400
    assert teacher.post('/message/', {**base, 'receive_group': ['nothing']}, format='json').status_code == 404
    assert teacher.post('/message/', base, format='json').status_code == 400
    assert len(teacher.get('/message/0/').json()) == 2

    student = login('student_a')
    received = student.get('/message/1/').json()
    assert len(received) == 2
    message = {'message_id': received[0]['id']}
    assert student.put('/message/', message, format='json').status_code == 200
    assert student.get('/message/1/').json()[0]['is_read'] is True
    assert student.delete('/message/', message, format='json').status_code == 403
    assert login('student_b').put('/message/', message, format='json').status_code == 404
    assert teacher.delete('/message/', message, format='json').status_code == 204

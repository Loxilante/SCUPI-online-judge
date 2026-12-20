import pytest
from django.contrib.auth.models import Group, User
from django.core.management import CommandError, call_command
from rest_framework.test import APIClient

from .conftest import PASSWORD, login


def test_login_returns_tokens_without_setting_cookies(world):
    client = APIClient()
    response = client.post('/login/', {'username': 'student_a', 'password': PASSWORD}, format='json')
    assert response.json()['role'] == 'student'
    assert not response.cookies


def test_wrong_password_and_anonymous_are_rejected(world):
    client = APIClient()
    assert client.post('/login/', {'username': 'student_a', 'password': 'x'}, format='json').status_code == 401
    assert client.get('/home/').status_code == 401


def test_role_change_takes_effect_without_logging_in_again(world):
    client = login('teacher_a')
    assert client.get('/home/user/').status_code == 200
    world.teacher_a.groups.set([Group.objects.get(name='student')])
    assert client.get('/home/user/').status_code == 403


def test_changing_password_revokes_existing_tokens(world):
    client = login('student_a')
    body = {'old_password': PASSWORD, 'new_password': 'another password'}
    assert client.put('/home/user/student_a/', body, format='json').status_code == 200
    assert client.get('/home/').status_code == 401

    # 旧的 refresh token 换来的 access token 同样不可用
    refreshed = APIClient().post('/refresh/', {'refresh': client.tokens['refresh']}, format='json')
    if refreshed.status_code == 200:
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {refreshed.json()['access']}")
        assert client.get('/home/').status_code == 401
    login('student_a', 'another password')


def test_password_rules(world):
    student, admin = login('student_a'), login('admin')
    wrong = {'old_password': 'wrong', 'new_password': 'n'}
    assert student.put('/home/user/student_a/', wrong, format='json').status_code == 400
    assert student.put('/home/user/student_b/', wrong, format='json').status_code == 403
    assert admin.put('/home/user/student_b/', wrong, format='json').status_code == 200
    # 管理员修改自己的密码仍然需要旧密码
    assert admin.put('/home/user/admin/', wrong, format='json').status_code == 400


def test_refresh_and_logout(world):
    client = login('student_a')
    refresh = {'refresh': client.tokens['refresh']}
    assert client.post('/refresh/', refresh, format='json').json()['access']
    assert client.post('/logout/', refresh, format='json').status_code == 204
    response = client.post('/refresh/', refresh, format='json')
    assert response.status_code == 401
    # 前端看到 token_not_valid 会再次续期，这里返回它会造成死循环
    assert 'code' not in response.json()


@pytest.mark.parametrize('body', [{}, {'refresh': ''}, {'refresh': 'garbage'}, {'refresh': None}])
def test_invalid_refresh_and_logout_do_not_crash(db, body):
    assert APIClient().post('/refresh/', body, format='json').status_code in (400, 401)
    assert APIClient().post('/logout/', body, format='json').status_code == 204


def test_refresh_for_deleted_user(world):
    client = login('student_a')
    world.student_a.delete()
    assert client.post('/refresh/', {'refresh': client.tokens['refresh']}, format='json').status_code == 401


def test_user_management(world):
    admin, teacher, student = login('admin'), login('teacher_a'), login('student_a')
    new_user = {
        'new_username': '2022141520000', 'new_user_password': 'pw', 'new_user_email': 'a@example.com',
        'new_user_group': 'student', 'new_user_first_name': '张三',
    }
    assert teacher.post('/home/user/', new_user, format='json').status_code == 403
    assert admin.post('/home/user/', new_user, format='json').status_code == 200
    assert admin.post('/home/user/', new_user, format='json').status_code == 400
    assert admin.post('/home/user/', {**new_user, 'new_username': 'x', 'new_user_group': 'root'},
                      format='json').status_code == 400
    assert teacher.get('/home/user/2022141520000/').json()['first_name'] == '张三'
    assert student.get('/home/user/2022141520000/').status_code == 403
    assert student.get('/home/user/').status_code == 403
    assert student.get('/home/user/student_a/').status_code == 200
    assert admin.delete('/home/user/', {'delete_username': '2022141520000'}, format='json').status_code == 200
    assert not User.objects.filter(username='2022141520000').exists()


def test_init_site_has_no_fixed_credentials(db, monkeypatch, capsys):
    monkeypatch.delenv('OJ_ADMIN_PASSWORD', raising=False)
    call_command('init_site')
    admin = User.objects.get()
    printed = capsys.readouterr().out.split('密码：')[1].split()[0]
    assert admin.check_password(printed)
    assert admin.groups.get().name == 'administrator'

    call_command('init_site')
    assert User.objects.count() == 1
    with pytest.raises(CommandError):
        call_command('init_site', demo=True)


def test_browser_preflight_from_the_frontend_is_allowed(db, settings):
    origin = settings.CORS_ALLOWED_ORIGINS[0]
    response = APIClient().options(
        '/login/', HTTP_ORIGIN=origin, HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
        # 前端 packages/axios 会为每个请求加上 X-Request-Id
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS='authorization,content-type,x-request-id',
    )
    assert response['Access-Control-Allow-Origin'] == origin
    allowed = {name.strip() for name in response['Access-Control-Allow-Headers'].split(',')}
    assert {'authorization', 'content-type', 'x-request-id'} <= allowed

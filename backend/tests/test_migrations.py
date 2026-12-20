"""用旧版本的表结构和数据验证升级，以及升级后能够回退。"""
import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

BEFORE = [('assignment', '0001_initial'), ('course', '0001_initial')]


def migrate(targets):
    executor = MigrationExecutor(connection)
    executor.migrate(targets)
    return MigrationExecutor(connection).loader.project_state(targets).apps


@pytest.mark.django_db(transaction=True)
def test_upgrade_and_rollback():
    latest = MigrationExecutor(connection).loader.graph.leaf_nodes()
    old = migrate(BEFORE)
    try:
        User, Group = old.get_model('auth', 'User'), old.get_model('auth', 'Group')
        user = User.objects.create(username='s1')
        roles = [Group.objects.create(name=name) for name in ('administrator', 'teacher', 'student')]
        course = Group.objects.create(name='算法')
        user.groups.set([roles[2], course])

        Assignment = old.get_model('assignment', 'Assignment')
        values = {'description': 'd', 'due_date': timezone.now()}
        first = Assignment.objects.create(course=course, name='hw', **values)
        duplicate = Assignment.objects.create(course=course, name='hw', **values)
        on_role = Assignment.objects.create(course=roles[1], name='hw', **values)
        problem = old.get_model('assignment', 'Problem').objects.create(
            assignment=first, title='t', content_problem='c', score=1, type='programming')
        submission = old.get_model('assignment', 'Submission').objects.create(
            user=user, problem=problem, content_answer='x', score=5)
        old.get_model('assignment', 'AIHistory').objects.create(problem=problem, history='{}')
        key = old.get_model('assignment', 'APIKey').objects.create(
            user=user, name='k', platform='Claude', api_key='sk-plain')

        migrate(latest)
        from assignment.models import APIKey, Assignment as NewAssignment, Submission
        from course.models import Course
        upgraded = Course.objects.get(name='算法')
        assert list(upgraded.members.values_list('username', flat=True)) == ['s1']
        assert NewAssignment.objects.get(id=first.id).name == 'hw'
        assert NewAssignment.objects.get(id=first.id).course == upgraded
        assert NewAssignment.objects.get(id=duplicate.id).name == f'hw ({duplicate.id})'
        assert NewAssignment.objects.get(id=on_role.id).course.name == 'teacher (group)'
        assert not Course.objects.filter(name__in=['administrator', 'teacher', 'student']).exists()
        assert Submission.objects.get(id=submission.id).status == Submission.DONE
        assert APIKey.objects.get(id=key.id).api_key == 'sk-plain'
        with connection.cursor() as cursor:
            cursor.execute('SELECT api_key FROM assignment_apikey')
            assert 'sk-plain' not in cursor.fetchone()[0]

        old = migrate(BEFORE)
        assert old.get_model('assignment', 'APIKey').objects.get(id=key.id).api_key == 'sk-plain'
        assert old.get_model('assignment', 'Assignment').objects.get(id=first.id).course.name == '算法'
    finally:
        migrate(latest)

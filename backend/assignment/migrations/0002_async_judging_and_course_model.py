"""作业改为关联 Course；提交增加判题状态；API Key 加密保存；移除 AI 历史记录。

AIHistory 中的学生代码和 AI 回复在 Submission 的 content_answer 和 comment 中都有，
因此直接删除该表不会丢失独有的数据。
"""
import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Count

import assignment.fields
import course.models

ROLES = ('administrator', 'teacher', 'student')


def link_assignments_to_courses(apps, schema_editor):
    Assignment = apps.get_model('assignment', 'Assignment')
    Course = apps.get_model('course', 'Course')
    courses = {}
    for item in Assignment.objects.select_related('course'):
        name = item.course.name
        if name not in courses:
            # 旧版本允许把作业布置在“teacher”这样的角色组下，为它们补建课程以免丢失
            course_name = f'{name} (group)' if name in ROLES else name
            courses[name], _ = Course.objects.get_or_create(name=course_name)
        item.new_course = courses[name]
        item.save(update_fields=['new_course'])


def link_assignments_to_groups(apps, schema_editor):
    Assignment = apps.get_model('assignment', 'Assignment')
    Group = apps.get_model('auth', 'Group')
    for item in Assignment.objects.select_related('new_course'):
        item.course, _ = Group.objects.get_or_create(name=item.new_course.name)
        item.save(update_fields=['course'])


def rename_duplicate_assignments(apps, schema_editor):
    """唯一约束生效前处理同一课程下的重名作业：保留最早的一个，其余在名字后加上 id。"""
    Assignment = apps.get_model('assignment', 'Assignment')
    duplicates = (
        Assignment.objects.values('course_id', 'name').annotate(total=Count('id')).filter(total__gt=1)
    )
    for group in list(duplicates):
        same_name = Assignment.objects.filter(course_id=group['course_id'], name=group['name'])
        for item in list(same_name.order_by('id'))[1:]:
            suffix = f' ({item.id})'
            item.name = item.name[:255 - len(suffix)] + suffix
            item.save(update_fields=['name'])


def encrypt_api_keys(apps, schema_editor):
    APIKey = apps.get_model('assignment', 'APIKey')
    for key in APIKey.objects.all():
        key.api_key = assignment.fields.encrypt(key.api_key)
        key.save(update_fields=['api_key'])


def decrypt_api_keys(apps, schema_editor):
    APIKey = apps.get_model('assignment', 'APIKey')
    for key in APIKey.objects.all():
        key.api_key = assignment.fields.decrypt(key.api_key)
        key.save(update_fields=['api_key'])


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('course', '0002_course'),
        ('assignment', '0001_initial'),
    ]

    operations = [
        # 作业所属课程：auth.Group -> course.Course
        migrations.AddField(
            model_name='assignment',
            name='new_course',
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+', to='course.course',
            ),
        ),
        migrations.AlterField(
            model_name='assignment',
            name='course',
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+', to='auth.group',
            ),
        ),
        migrations.RunPython(link_assignments_to_courses, link_assignments_to_groups),
        migrations.RemoveField(model_name='assignment', name='course'),
        migrations.RenameField(model_name='assignment', old_name='new_course', new_name='course'),
        migrations.AlterField(
            model_name='assignment',
            name='course',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE, related_name='assignments', to='course.course',
            ),
        ),
        migrations.AlterField(
            model_name='assignment',
            name='name',
            field=models.CharField(max_length=255, validators=[course.models.validate_assignment_name]),
        ),
        migrations.RunPython(rename_duplicate_assignments, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='assignment',
            constraint=models.UniqueConstraint(
                fields=('course', 'name'), name='unique_assignment_name_per_course',
            ),
        ),
        # 判题状态。已有的提交都视为已完成
        migrations.AddField(
            model_name='submission',
            name='status',
            field=models.CharField(
                choices=[
                    ('pending', 'Pending'), ('judging', 'Judging'), ('reviewing', 'Reviewing'),
                    ('done', 'Done'), ('error', 'Error'),
                ],
                db_index=True, default='done', max_length=10,
            ),
        ),
        migrations.CreateModel(
            name='CodeRun',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_time', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('request', models.JSONField()),
                ('result', models.JSONField(null=True)),
                ('user', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL,
                )),
            ],
        ),
        migrations.DeleteModel(name='AIHistory'),
        # 必须先加密再换字段类型：新类型在读取时会解密
        migrations.RunPython(encrypt_api_keys, decrypt_api_keys),
        migrations.AlterField(
            model_name='apikey',
            name='api_key',
            field=assignment.fields.EncryptedTextField(),
        ),
    ]

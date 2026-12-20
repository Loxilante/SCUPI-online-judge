"""新增 Course 模型，并把原来用 auth.Group 表示的课程和成员复制过来。"""
from django.conf import settings
from django.db import migrations, models

import course.models

ROLES = ('administrator', 'teacher', 'student')


def copy_groups_to_courses(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Course = apps.get_model('course', 'Course')
    for group in Group.objects.exclude(name__in=ROLES).order_by('id'):
        new_course = Course.objects.create(name=group.name)
        new_course.members.set(group.user_set.all())


def copy_courses_to_groups(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Course = apps.get_model('course', 'Course')
    for old_course in Course.objects.order_by('id'):
        group, _ = Group.objects.get_or_create(name=old_course.name)
        group.user_set.set(old_course.members.all())


class Migration(migrations.Migration):

    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
        ('course', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Course',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=150, unique=True, validators=[course.models.validate_course_name])),
                ('members', models.ManyToManyField(blank=True, related_name='courses', to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ['id']},
        ),
        migrations.RunPython(copy_groups_to_courses, copy_courses_to_groups),
    ]

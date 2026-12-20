from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

# 课程名和作业名会出现在 URL 中，这些名字与固定路由冲突
RESERVED_COURSE_NAMES = {'user', 'administrator', 'teacher', 'student'}
RESERVED_ASSIGNMENT_NAMES = {'member'}


def validate_url_name(value, reserved=frozenset()):
    """检查名字能否安全地作为 URL 的一段路径。"""
    if not value.strip():
        raise ValidationError('名称不能为空')
    if '/' in value or '\\' in value or value in ('.', '..'):
        raise ValidationError('名称不能包含斜杠，也不能是 . 或 ..')
    if not value.isprintable():
        raise ValidationError('名称不能包含控制字符')
    if value.lower() in reserved:
        raise ValidationError(f'{value} 是系统保留名称')


def validate_course_name(value):
    validate_url_name(value, RESERVED_COURSE_NAMES)


def validate_assignment_name(value):
    validate_url_name(value, RESERVED_ASSIGNMENT_NAMES)


class Course(models.Model):
    name = models.CharField(max_length=150, unique=True, validators=[validate_course_name])
    members = models.ManyToManyField(User, related_name='courses', blank=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return self.name


class Message(models.Model):
    ORDINARY = 'ordinary'
    URGENT = 'urgent'
    MESSAGE_LEVEL_CHOICES = [
        (ORDINARY, 'Ordinary'),
        (URGENT, 'Urgent'),
    ]

    sender = models.ForeignKey(User, related_name='sent_messages', on_delete=models.CASCADE)
    level = models.CharField(max_length=10, choices=MESSAGE_LEVEL_CHOICES, default=ORDINARY)
    title = models.CharField(max_length=255)
    content = models.TextField()
    sent_time = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-sent_time']

    def __str__(self):
        return self.title

    def to_dict(self):
        return {
            'sender': self.sender.first_name,
            'level': self.level,
            'title': self.title,
            'content': self.content,
            'sent_time': self.sent_time,
        }


class MessageRead(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    is_read = models.BooleanField(default=False)

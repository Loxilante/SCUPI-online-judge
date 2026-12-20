import os
import uuid

from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

from course.models import Course, validate_assignment_name

from .fields import EncryptedTextField


class APIKey(models.Model):
    PLATFORM_CHOICES = [
        ('ChatGPT', 'ChatGPT'),
        ('DeepSeek', 'DeepSeek'),
        ('Gemini', 'Gemini'),
        ('Claude', 'Claude'),
        ('Grok', 'Grok'),
        ('Doubao', 'Doubao'),
        ('KIMI', 'KIMI'),
        ('Qwen', 'Qwen'),
        ('Hunyuan', 'Hunyuan'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='api_tokens')
    name = models.CharField(max_length=255)
    api_key = EncryptedTextField()
    platform = models.CharField(max_length=100, choices=PLATFORM_CHOICES)
    created_time = models.DateTimeField(auto_now_add=True)


class Assignment(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='assignments')
    name = models.CharField(max_length=255, validators=[validate_assignment_name])
    description = models.TextField()
    created_time = models.DateTimeField(default=timezone.now)
    due_date = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['course', 'name'], name='unique_assignment_name_per_course'),
        ]

    def __str__(self):
        return self.name


class Problem(models.Model):
    PROGRAMMING = 'programming'  # 编程题
    CHOICE = 'choice'  # 选择题
    TEXT = 'text'  # 简答题或填空题

    PROBLEM_TYPE_CHOICES = [
        (PROGRAMMING, 'Programming'),
        (CHOICE, 'Choice'),
        (TEXT, 'Text'),
    ]

    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name='problems')
    title = models.CharField(max_length=255)
    # 题面和选项，格式见 assignment/answers.py
    content_problem = models.TextField()
    score = models.IntegerField()
    type = models.CharField(max_length=165, choices=PROBLEM_TYPE_CHOICES)
    response_limit = models.IntegerField(null=True, blank=True)
    non_programming_answer = models.TextField(null=True, blank=True)

    allow_ai = models.BooleanField(default=False)
    selected_key = models.ForeignKey(APIKey, on_delete=models.SET_NULL, null=True, blank=True)
    # prompt相关
    sample = models.TextField(null=True, blank=True)
    sample_explanation = models.TextField(null=True, blank=True)
    style_criteria = models.TextField(null=True, blank=True)
    implement_criteria = models.TextField(null=True, blank=True)
    additional = models.TextField(null=True, blank=True)


class Submission(models.Model):
    PENDING = 'pending'  # 排队等待判题
    JUDGING = 'judging'  # 正在运行测试用例
    REVIEWING = 'reviewing'  # 用例得分已确定，正在等待 AI 评审
    DONE = 'done'
    ERROR = 'error'  # 判题系统故障，不计入提交次数

    STATUS_CHOICES = [
        (PENDING, 'Pending'),
        (JUDGING, 'Judging'),
        (REVIEWING, 'Reviewing'),
        (DONE, 'Done'),
        (ERROR, 'Error'),
    ]
    UNFINISHED = (PENDING, JUDGING, REVIEWING)

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    problem = models.ForeignKey(Problem, on_delete=models.CASCADE)
    submit_time = models.DateTimeField(default=timezone.now)
    content_answer = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=DONE, db_index=True)
    score = models.IntegerField(null=True, blank=True)
    comment = models.TextField(null=True, blank=True)
    # AI 给出的参考分，不计入 score。null 表示没有评审或评审失败，与 0 分不同
    stylescore = models.IntegerField(null=True, blank=True)
    implescore = models.IntegerField(null=True, blank=True)


class CodeAnswer(models.Model):
    """编程题的一个测试用例"""

    problem = models.ForeignKey(Problem, on_delete=models.CASCADE)
    command_line_arguments = models.CharField(max_length=100, null=True, blank=True, default=None)
    standard_input = models.TextField(null=True, blank=True, default=None)
    standard_output = models.TextField()
    time_limit = models.IntegerField(default=10000)  # 单位为 ms
    space_limit = models.IntegerField(default=10000)  # 单位为 KB
    score = models.IntegerField()


class CodeRun(models.Model):
    """一次“预运行”。只用于把结果交还给发起者，不影响成绩，旧记录会自动清理。"""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_time = models.DateTimeField(auto_now_add=True, db_index=True)
    request = models.JSONField()
    result = models.JSONField(null=True)


class Image(models.Model):
    problem = models.ForeignKey(Problem, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    image = models.ImageField(upload_to='images/')

    def delete(self, *args, **kwargs):
        # 删除文件系统中的文件
        if self.image:
            image_path = os.path.join(settings.MEDIA_ROOT, self.image.name)
            if os.path.isfile(image_path):
                os.remove(image_path)
        return super().delete(*args, **kwargs)

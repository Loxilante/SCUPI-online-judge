from rest_framework import serializers

from .models import APIKey, Assignment, CodeAnswer, Image, Problem, Submission

AI_SETTING_FIELDS = ['sample', 'sample_explanation', 'style_criteria', 'implement_criteria', 'additional']


class AssignmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Assignment
        fields = ['name', 'description', 'created_time', 'due_date']
        read_only_fields = ['created_time']


class ProblemSerializer(serializers.ModelSerializer):
    """包含答案，只能返回给教师，或在作业截止后返回给学生"""

    class Meta:
        model = Problem
        fields = [
            'id', 'title', 'content_problem', 'score', 'type', 'response_limit',
            'non_programming_answer', 'allow_ai', 'selected_key', *AI_SETTING_FIELDS,
        ]
        read_only_fields = ['id']


class ProblemStudentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Problem
        fields = ['id', 'title', 'content_problem', 'score', 'type', 'response_limit']


class ProblemAISettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Problem
        fields = AI_SETTING_FIELDS


class ImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Image
        fields = ['id', 'problem', 'image', 'name']
        read_only_fields = ['id', 'problem']


class CodeAnswerSerializer(serializers.ModelSerializer):
    class Meta:
        model = CodeAnswer
        fields = [
            'id', 'command_line_arguments', 'standard_input', 'standard_output',
            'time_limit', 'space_limit', 'score',
        ]
        read_only_fields = ['id']
        extra_kwargs = {
            # 首尾空白是测试数据的一部分，不能去掉
            'standard_input': {'trim_whitespace': False},
            'standard_output': {'trim_whitespace': False, 'allow_blank': True},
            'time_limit': {'min_value': 1, 'max_value': 100_000},
            'space_limit': {'min_value': 1, 'max_value': 2_097_152},
        }


class APIKeySerializer(serializers.ModelSerializer):
    key_display = serializers.SerializerMethodField()
    created_time = serializers.DateTimeField(format='%Y-%m-%d', read_only=True)

    class Meta:
        model = APIKey
        fields = ['id', 'name', 'api_key', 'platform', 'key_display', 'created_time']
        extra_kwargs = {'api_key': {'write_only': True}}

    def get_key_display(self, obj):
        """只显示开头 5 个字符和结尾 4 个字符；较短的 Key 完全隐藏"""
        if len(obj.api_key) >= 16:
            return f'{obj.api_key[:5]}...{obj.api_key[-4:]}'
        return '...'


class SubmissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Submission
        fields = [
            'id', 'user_id', 'problem_id', 'submit_time', 'content_answer', 'status',
            'score', 'comment', 'stylescore', 'implescore',
        ]


class GradingSerializer(serializers.ModelSerializer):
    """教师手动批改"""

    class Meta:
        model = Submission
        fields = ['score', 'comment', 'stylescore', 'implescore']
        extra_kwargs = {
            'score': {'required': True, 'allow_null': False, 'min_value': 0},
            'stylescore': {'min_value': 0, 'max_value': 100},
            'implescore': {'min_value': 0, 'max_value': 100},
        }


class CodeRunSerializer(serializers.Serializer):
    code = serializers.CharField(trim_whitespace=False)
    command_line_arguments = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, max_length=1000,
    )
    standard_input = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, trim_whitespace=False, max_length=1_000_000,
    )
    time_limit = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    space_limit = serializers.IntegerField(required=False, allow_null=True, min_value=1)

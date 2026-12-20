from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path

from assignment.views import (
    APIKeyDetailView,
    APIKeyView,
    AssignmentView,
    CodeAnswerView,
    GetAssignmentScoreView,
    GetStuScoreView,
    ImageView,
    ProblemAISettingsView,
    ProblemView,
    QuestionDetailView,
    RunCodeView,
    SubmissionStatusView,
    SubmissionView,
)
from course.views import CourseView, MessageView
from user.views import LoginView, LogoutView, TokenRefreshView, UserView

from .view import rootView

# 课程名和作业名直接出现在路径中。新增固定路由时，如果会与它们冲突，
# 需要同时更新 course/models.py 中的保留名称。
ASSIGNMENT = 'home/<str:coursename>/<str:assignmentname>/'

urlpatterns = [
    path('', rootView),
    path('admin/', admin.site.urls),
    path('login/', LoginView.as_view()),
    path('logout/', LogoutView.as_view()),
    path('refresh/', TokenRefreshView.as_view()),
    path('message/', MessageView.as_view()),
    path('message/<int:received>/', MessageView.as_view()),
    path('runcode/', RunCodeView.as_view()),
    path('runcode/<uuid:run_id>/', RunCodeView.as_view()),
    path('home/', CourseView.as_view()),
    path('home/user/', UserView.as_view()),
    path('home/user/apikeys/', APIKeyView.as_view()),
    path('home/user/apikeys/<int:id>/', APIKeyDetailView.as_view()),
    path('home/user/<str:username>/', UserView.as_view()),
    path('home/<str:coursename>/', AssignmentView.as_view()),
    path('home/<str:coursename>/member/', CourseView.as_view()),
    path(ASSIGNMENT, ProblemView.as_view()),
    path(ASSIGNMENT + 'submit/', SubmissionView.as_view()),
    path(ASSIGNMENT + 'submission/<int:submission_id>/', SubmissionStatusView.as_view()),
    path(ASSIGNMENT + 'programming/<int:problem_id>/', CodeAnswerView.as_view()),
    path(ASSIGNMENT + 'image/<int:problem_id>/', ImageView.as_view()),
    path(ASSIGNMENT + 'ai/<int:problem_id>/', ProblemAISettingsView.as_view()),
    path(ASSIGNMENT + 'getscore/', GetAssignmentScoreView.as_view()),
    path(ASSIGNMENT + 'getscore/<str:student>/', GetAssignmentScoreView.as_view()),
    path(ASSIGNMENT + 'getstuscore/<str:student>/', GetStuScoreView.as_view()),
    path(ASSIGNMENT + '<int:problem_id>/', QuestionDetailView.as_view()),
    path(ASSIGNMENT + '<int:problem_id>/<str:student>/', QuestionDetailView.as_view()),
    # 仅在 DEBUG 时生效，线上由 Nginx/Apache 提供 /media/
    *static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT),
]

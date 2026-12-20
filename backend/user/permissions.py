from rest_framework.permissions import BasePermission

from .roles import is_administrator, is_staff_member


class IsAdministrator(BasePermission):
    def has_permission(self, request, view):
        return is_administrator(request.user)


class IsTeacherOrAdministrator(BasePermission):
    def has_permission(self, request, view):
        return is_staff_member(request.user)

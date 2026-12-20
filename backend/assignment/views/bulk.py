"""批量修改和删除。要么全部成功，要么完全不生效。"""
from django.db import transaction
from rest_framework.exceptions import NotFound, ValidationError


def require_rows(rows):
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValidationError({'error': 'a list of objects is required'})
    return rows


def fetch_all(queryset, ids):
    """按 id 取出一组对象并保持顺序。任何一个不在 queryset 范围内就返回 404。"""
    if not isinstance(ids, list):
        raise ValidationError({'error': 'a list of ids is required'})
    try:
        wanted = [int(item) for item in ids]
    except (TypeError, ValueError):
        raise ValidationError({'error': 'invalid id'}) from None
    found = queryset.in_bulk(wanted)
    for item in wanted:
        if item not in found:
            raise NotFound(f"id {item} doesn't exist")
    return [found[item] for item in wanted]


def update_all(queryset, serializer_class, rows):
    instances = fetch_all(queryset, [row.get('id') for row in require_rows(rows)])
    serializers = [
        serializer_class(instance, data=row, partial=True) for instance, row in zip(instances, rows)
    ]
    for serializer in serializers:
        serializer.is_valid(raise_exception=True)
    with transaction.atomic():
        for serializer in serializers:
            serializer.save()
    return [serializer.data for serializer in serializers]


def delete_all(queryset, ids):
    instances = fetch_all(queryset, ids)
    with transaction.atomic():
        for instance in instances:
            instance.delete()

from django import template
from django.conf import settings
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def fontawesome_css():
    """Font Awesome CSS 링크 태그 (wagtailfontawesome 1.1.4와 같은 출력).

    원본처럼 STATIC_URL을 문자열로 이어 붙인다({% static %}을 쓰면 운영의 Manifest 해시가 붙어 HTML이 달라진다).
    """
    return mark_safe(
        '<link rel="stylesheet" href="{static}wagtailfontawesome/css/fontawesome.css">'.format(
            static=settings.STATIC_URL,
        )
    )

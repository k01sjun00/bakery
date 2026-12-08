from django.templatetags.static import static
from django.utils.html import format_html

from wagtail import hooks


@hooks.register('insert_global_admin_css')
def import_wagtailfontawesome_stylesheet():
    # 관리자 메뉴·블록의 fa- 아이콘용 (wagtailfontawesome 1.1.4와 같은 동작)
    return format_html('<link rel="stylesheet" href="{}">', static('wagtailfontawesome/css/wagtailfontawesome.css'))

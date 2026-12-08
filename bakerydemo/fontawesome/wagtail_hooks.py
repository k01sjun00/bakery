from django.templatetags.static import static
from django.utils.html import format_html

try:  # Wagtail 3.0+
    from wagtail import hooks
except ImportError:  # Wagtail 2.x
    from wagtail.core import hooks


@hooks.register('insert_global_admin_css')
def import_wagtailfontawesome_stylesheet():
    # 관리자 메뉴·블록의 fa- 아이콘용 (wagtailfontawesome 1.1.4와 같은 동작)
    return format_html('<link rel="stylesheet" href="{}">', static('wagtailfontawesome/css/wagtailfontawesome.css'))

from django.apps import AppConfig


class FontAwesomeConfig(AppConfig):
    """wagtailfontawesome 1.1.4(MIT)의 공개 화면용 부분을 이 저장소로 옮긴 앱.

    원래 패키지는 Wagtail 2.x 모듈 경로(core)와 pkg_resources를 import해 Wagtail 5 이상에서 로드되지 않는다.
    템플릿 태그 라이브러리 이름(wagtailfontawesome)과 정적 파일 경로(wagtailfontawesome/...)를
    그대로 유지하므로 템플릿과 렌더링되는 HTML은 바뀌지 않는다.
    """

    name = 'bakerydemo.fontawesome'
    label = 'bakerydemo_fontawesome'
    verbose_name = 'Font Awesome'

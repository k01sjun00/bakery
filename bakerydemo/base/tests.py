import shutil
import tempfile

from django.core.management import call_command
from django.test import TestCase, override_settings


def get_page_model():
    # 7단계에서 wagtail.core → wagtail 이름 변경이 일어나도 테스트가 그대로 동작하도록 한다.
    try:
        from wagtail.models import Page
    except ImportError:
        from wagtail.core.models import Page
    return Page


_MEDIA = tempfile.mkdtemp(prefix='bakerydemo-test-media-')

PAGES = [
    '/', '/about/', '/blog/', '/blog/bread-circuses/', '/breads/', '/breads/anadama-bread/',
    '/contact-us/', '/gallery/', '/locations/', '/locations/london/',
]


@override_settings(MEDIA_ROOT=_MEDIA, ALLOWED_HOSTS=['*'])
class SmokeTests(TestCase):
    """초기 데이터를 올린 뒤 주요 화면이 오류 없이 렌더링되는지 확인한다 (ui-freeze 기준선)."""

    @classmethod
    def setUpTestData(cls):
        call_command('load_initial_data')

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(_MEDIA, ignore_errors=True)

    def test_pages_render(self):
        for path in PAGES:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path, HTTP_HOST='localhost').status_code, 200)

    def test_unknown_page_is_404(self):
        self.assertEqual(self.client.get('/no-such-page/', HTTP_HOST='localhost').status_code, 404)

    def test_search(self):
        resp = self.client.get('/search/', {'q': 'bread'}, HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Search results')

    def test_search_without_query(self):
        resp = self.client.get('/search/', HTTP_HOST='localhost')
        self.assertContains(resp, 'You didn’t search for anything!')

    def test_search_escapes_query(self):
        resp = self.client.get('/search/', {'q': '<script>x</script>'}, HTTP_HOST='localhost')
        self.assertNotContains(resp, '<script>x</script>')

    def test_api_pages(self):
        resp = self.client.get('/api/v2/pages/', HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('items', resp.json())

    def test_sitemap(self):
        self.assertEqual(self.client.get('/sitemap.xml', HTTP_HOST='localhost').status_code, 200)

    def test_admin_login(self):
        self.assertEqual(self.client.get('/admin/login/', HTTP_HOST='localhost').status_code, 200)


@override_settings(MEDIA_ROOT=_MEDIA, ALLOWED_HOSTS=['*'])
class AdminTests(TestCase):
    """관리자 화면 검증. 프레임워크 업그레이드(7단계)에서 가장 먼저 깨지는 영역이다."""

    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth import get_user_model
        call_command('load_initial_data')
        cls.admin = get_user_model().objects.create_superuser('verify-admin', 'a@example.com', 'pw-for-tests-123')

    def setUp(self):
        self.client.force_login(self.admin)

    def get(self, path):
        return self.client.get(path, HTTP_HOST='localhost')

    def test_dashboard_and_explorer(self):
        for path in ['/admin/', '/admin/pages/', '/admin/pages/search/?q=bread']:
            with self.subTest(path=path):
                self.assertEqual(self.get(path).status_code, 200)

    def test_every_page_edit_view(self):
        Page = get_page_model()
        pages = Page.objects.filter(depth__gt=1)
        self.assertGreater(pages.count(), 20)
        for page in pages:
            with self.subTest(page=page.url_path):
                self.assertEqual(self.get('/admin/pages/%d/edit/' % page.id).status_code, 200)

    def test_every_page_preview_free_listing(self):
        Page = get_page_model()
        for page in Page.objects.filter(depth=2):
            with self.subTest(page=page.url_path):
                self.assertEqual(self.get('/admin/pages/%d/' % page.id).status_code, 200)

    def test_media_and_settings_screens(self):
        paths = ['/admin/images/', '/admin/documents/', '/admin/snippets/', '/admin/users/',
                 '/admin/sites/', '/admin/redirects/', '/admin/account/', '/admin/login/']
        for path in paths:
            with self.subTest(path=path):
                self.assertIn(self.get(path).status_code, (200, 302))

    def test_modeladmin_menus(self):
        for path in ['/admin/breads/breadingredient/', '/admin/breads/breadtype/',
                     '/admin/breads/country/', '/admin/base/people/', '/admin/base/footertext/']:
            with self.subTest(path=path):
                self.assertEqual(self.get(path).status_code, 200)

    def test_django_admin(self):
        self.assertEqual(self.get('/django-admin/').status_code, 200)


class SettingsTests(TestCase):
    """환경별 설정 분리(3단계) 검증. 설정 모듈을 별도 프로세스에서 읽어 환경변수 조합을 확인한다."""

    def settings_value(self, module, expr, env=None):
        import os
        import subprocess
        import sys
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent.parent
        e = {k: v for k, v in os.environ.items() if not k.startswith('DJANGO_') and k != 'GOOGLE_MAP_API_KEY'}
        e.update(env or {})
        code = 'import %s as s; print(%s)' % (module, expr)
        out = subprocess.run([sys.executable, '-W', 'ignore', '-c', code], cwd=root, env=e,
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr[-500:])
        return out.stdout.strip().splitlines()[-1]

    def test_debug_toolbar_only_in_dev(self):
        expr = "'debug_toolbar' in s.INSTALLED_APPS"
        self.assertEqual(self.settings_value('bakerydemo.settings.base', expr), 'False')
        self.assertEqual(self.settings_value('bakerydemo.settings.dev', expr), 'True')

    def test_secret_key_comes_from_environment(self):
        old_leaked_key_prefix = 'c6u0-9c!7nil'
        default = self.settings_value('bakerydemo.settings.dev', 's.SECRET_KEY')
        self.assertNotIn(old_leaked_key_prefix, default)
        self.assertEqual(
            self.settings_value('bakerydemo.settings.dev', 's.SECRET_KEY', {'DJANGO_SECRET_KEY': 'from-env'}),
            'from-env')

    def test_no_leaked_secret_in_source(self):
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent
        text = (root / 'settings' / 'base.py').read_text(encoding='utf-8')
        self.assertNotIn('c6u0-9c!7nil', text)

    def test_maps_key_env_override_keeps_default(self):
        mod = 'bakerydemo.settings.dev'
        self.assertTrue(self.settings_value(mod, 's.GOOGLE_MAP_API_KEY').startswith('AIzaSyD31'))
        self.assertEqual(self.settings_value(mod, 's.GOOGLE_MAP_API_KEY', {'GOOGLE_MAP_API_KEY': 'k'}), 'k')

    def test_debug_defaults(self):
        self.assertEqual(self.settings_value('bakerydemo.settings.base', 's.DEBUG'), 'False')
        self.assertEqual(self.settings_value('bakerydemo.settings.dev', 's.DEBUG'), 'True')

    def production_value(self, expr, env=None):
        import importlib.util
        for mod in ('dj_database_url', 'django_cache_url', 'whitenoise'):
            if importlib.util.find_spec(mod) is None:
                self.skipTest('운영 의존성(%s)이 설치되어 있지 않다' % mod)
        return self.settings_value('bakerydemo.settings.production', expr, env)

    def test_production_defaults_are_safe_and_unchanged(self):
        self.assertEqual(self.production_value('s.DEBUG'), 'False')
        self.assertEqual(self.production_value("'debug_toolbar' in s.INSTALLED_APPS"), 'False')
        self.assertEqual(self.production_value('s.SESSION_COOKIE_SECURE'), 'False')
        self.assertEqual(self.production_value('s.SECURE_HSTS_SECONDS'), '0')
        self.assertEqual(self.production_value('s.BASE_URL'), 'http://localhost:8000')

    def test_production_secure_options_follow_environment(self):
        env = {'DJANGO_SECURE_SSL_REDIRECT': 'on', 'DJANGO_SECURE_HSTS_SECONDS': '3600',
               'BASE_URL': 'https://example.test', 'DJANGO_SECRET_KEY': 'k'}
        self.assertEqual(self.production_value('s.SESSION_COOKIE_SECURE', env), 'True')
        self.assertEqual(self.production_value('s.CSRF_COOKIE_SECURE', env), 'True')
        self.assertEqual(self.production_value('s.SECURE_HSTS_SECONDS', env), '3600')
        self.assertEqual(self.production_value('s.BASE_URL', env), 'https://example.test')
        self.assertEqual(self.production_value('s.SECRET_KEY', env), 'k')

    # 5단계: dj-database-url 0.4.1 버그 수정 확인
    def test_postgres_url_uses_existing_engine(self):
        env = {'DATABASE_URL': 'postgres://u:p@db/app_db', 'DJANGO_SECRET_KEY': 'k'}
        engine = self.production_value("s.DATABASES['default']['ENGINE']", env)
        self.assertEqual(engine, 'django.db.backends.postgresql')
        self.assertEqual(self.production_value("s.DATABASES['default']['NAME']", env), 'app_db')

    # 5단계: 유지하기로 한 S3·GCS·Elasticsearch 분기가 실제로 로드되는지 확인
    def storage_class(self, env):
        env = dict(env, DJANGO_SECRET_KEY='k', DJANGO_SETTINGS_MODULE='bakerydemo.settings.production')
        expr = ("__import__('django.utils.module_loading', fromlist=['x'])"
                ".import_string(s.DEFAULT_FILE_STORAGE).__name__")
        return self.production_value(expr, env)

    def test_s3_branch_loads(self):
        # django-storages 1.14부터 S3Boto3Storage는 S3Storage의 별칭이다 (설정 경로는 그대로 유효).
        self.assertIn(self.storage_class({'AWS_STORAGE_BUCKET_NAME': 'bucket'}), ('S3Storage', 'S3Boto3Storage'))

    def test_gcs_branch_loads(self):
        self.assertEqual(self.storage_class({'GS_BUCKET_NAME': 'bucket'}), 'GoogleCloudStorage')

    def test_elasticsearch_branch_loads(self):
        expr = "s.WAGTAILSEARCH_BACKENDS['default']['BACKEND']"
        for extra in ({'AWS_ACCESS_KEY_ID': 'a', 'AWS_SECRET_ACCESS_KEY': 'b', 'AWS_REGION': 'eu-west-1'},
                      {'AWS_REGION': 'eu-west-1'}):
            with self.subTest(auth=sorted(extra)):
                env = dict(extra, ELASTICSEARCH_ENDPOINT='search.example.test', DJANGO_SECRET_KEY='k')
                self.assertEqual(self.production_value(expr, env), 'wagtail.search.backends.elasticsearch5')


@override_settings(MEDIA_ROOT=_MEDIA, ALLOWED_HOSTS=['*'])
class QueryCountTests(TestCase):
    """페이지별 DB 쿼리 수 상한 (4단계). 최적화 전 값을 기준으로 고정하고, 개선하면 상한을 낮춘다."""

    # 경로: 상한. 첫 요청의 캐시 효과를 없애기 위해 한 번 호출(워밍업)한 뒤 두 번째 요청을 센다.
    CEILINGS = {
        '/': 38,
        '/breads/': 27,
        '/blog/': 24,
        '/locations/': 21,
        '/search/?q=bread': 26,
        '/contact-us/': 15,
    }

    @classmethod
    def setUpTestData(cls):
        call_command('load_initial_data')

    def count(self, path):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        self.client.get(path, HTTP_HOST='localhost')
        with CaptureQueriesContext(connection) as ctx:
            resp = self.client.get(path, HTTP_HOST='localhost')
        self.assertEqual(resp.status_code, 200)
        return len(ctx)

    def test_query_counts_within_ceiling(self):
        for path, ceiling in self.CEILINGS.items():
            with self.subTest(path=path):
                self.assertLessEqual(self.count(path), ceiling)

import json
import os
import tempfile

from django.conf import settings
from django.core.files.storage import default_storage, FileSystemStorage
from django.core.management.base import BaseCommand
from django.core.management import call_command

from wagtail.models import Site, Page


# 픽스처(bakerydemo.json)는 화면 불변 파일이라 고치지 않는다. 대신 읽을 때 지금 Wagtail의
# 모델 이름·필드에 맞게 바꿔서 불러온다. 업그레이드 단계마다 필요한 변환을 여기에 더한다.
MODEL_RENAMES = {
    # Wagtail 5.0: 검색어 기록 모델이 search_promotions 앱으로 이전 (6.0에서 예전 모델 삭제)
    'wagtailsearch.query': 'wagtailsearchpromotions.query',
    'wagtailsearch.querydailyhits': 'wagtailsearchpromotions.querydailyhits',
}


def convert_fixture(objects):
    """예전 Wagtail용 픽스처 항목을 현재 버전에 맞게 바꾼 목록을 돌려준다."""
    converted = []
    for obj in objects:
        obj = dict(obj, fields=dict(obj['fields']))
        obj['model'] = MODEL_RENAMES.get(obj['model'], obj['model'])
        converted.append(obj)
    return converted


class Command(BaseCommand):
    def _copy_files(self, local_storage, path):
        """
        Recursively copy files from local_storage to default_storage. Used
        to automatically bootstrap the media directory (both locally and on
        cloud providers) with the images linked from the initial data (and
        included in MEDIA_ROOT).
        """
        directories, file_names = local_storage.listdir(path)
        for directory in directories:
            self._copy_files(local_storage, path + directory + '/')
        for file_name in file_names:
            with local_storage.open(path + file_name) as file_:
                default_storage.save(path + file_name, file_)

    def handle(self, **options):
        fixtures_dir = os.path.join(settings.PROJECT_DIR, 'base', 'fixtures')
        fixture_file = os.path.join(fixtures_dir, 'bakerydemo.json')

        print("Copying media files to configured storage...")
        local_storage = FileSystemStorage(os.path.join(fixtures_dir, 'media'))
        self._copy_files(local_storage, '')  # file storage paths are relative

        # Wagtail creates default Site and Page instances during install, but we already have
        # them in the data load. Remove the auto-generated ones.
        if Site.objects.filter(hostname='localhost').exists():
            Site.objects.get(hostname='localhost').delete()
        if Page.objects.filter(title='Welcome to your new Wagtail site!').exists():
            Page.objects.get(title='Welcome to your new Wagtail site!').delete()

        with open(fixture_file, encoding='utf-8') as f:
            objects = convert_fixture(json.load(f))
        with tempfile.TemporaryDirectory() as tmp:
            converted_file = os.path.join(tmp, 'bakerydemo.json')
            with open(converted_file, 'w', encoding='utf-8') as f:
                json.dump(objects, f)
            call_command('loaddata', converted_file, verbosity=0)
        call_command('update_index', verbosity=0)

        print("Awesome. Your data is loaded! The bakery's doors are almost ready to open...")

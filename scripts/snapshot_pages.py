"""화면 스냅샷 도구 (ui-freeze 규칙 검증용).

사용법:
    python scripts/snapshot_pages.py <출력 디렉터리>
    python scripts/snapshot_pages.py --compare <기준 디렉터리> <새 디렉터리>

사이트 주요 페이지와 거기서 한 단계 링크된 내부 페이지를 받아 정규화한 HTML로 저장한다.
요청마다 달라지는 값(csrf 토큰 등)은 제거한다.
"""
import os
import re
import sys
import difflib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEEDS = ['/', '/breads/', '/blog/', '/locations/', '/contact-us/', '/search/?q=bread']
LINK = re.compile(r'href="(/[^"#?]*/)"')
SKIP = ('/static/', '/media/', '/admin/', '/django-admin/', '/documents/', '/__debug__/', '/api/')


def normalize(html):
    html = re.sub(r'name="csrfmiddlewaretoken" value="[^"]+"', 'name="csrfmiddlewaretoken" value="X"', html)
    # 같은 이름의 렌디션 파일이 이미 있으면 Django가 무작위 7자 접미사를 붙인다 (화면 내용은 동일)
    rendition = (r'(\.(?:fill|width|height|max|min|scale|original)[^"\'\s/.]*)'
                 r'_[A-Za-z0-9]{7}(\.(?:jpe?g|png|gif|webp|svg))')
    html = re.sub(rendition, r'\1\2', html)
    html = re.sub(r'\r\n', '\n', html)
    return re.sub(r'[ \t]+\n', '\n', html)


def snapshot(out):
    sys.path.insert(0, str(ROOT))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bakerydemo.settings.dev')
    import django
    django.setup()
    from django.test import Client
    client = Client(HTTP_HOST='localhost')
    out.mkdir(parents=True, exist_ok=True)
    seen, queue = {}, list(SEEDS)
    while queue:
        path = queue.pop(0)
        if path in seen:
            continue
        resp = client.get(path)
        seen[path] = resp.status_code
        body = resp.content.decode('utf-8', 'replace')
        name = re.sub(r'[^A-Za-z0-9]+', '_', path).strip('_') or 'home'
        (out / (name + '.html')).write_text(normalize(body), encoding='utf-8', newline='\n')
        if path in SEEDS and resp.status_code == 200:
            for link in LINK.findall(body):
                if not link.startswith(SKIP) and link not in seen and link not in queue:
                    queue.append(link)
    (out / '_status.txt').write_text(
        ''.join('%s %s\n' % (v, k) for k, v in sorted(seen.items())), encoding='utf-8', newline='\n')
    print('saved %d pages to %s' % (len(seen), out))


def compare(base, new):
    bad = 0
    for f in sorted(base.glob('*')):
        other = new / f.name
        if not other.exists():
            print('MISSING', f.name)
            bad += 1
            continue
        a, b = f.read_text(encoding='utf-8'), other.read_text(encoding='utf-8')
        if a != b:
            bad += 1
            print('DIFF', f.name)
            print(''.join(list(difflib.unified_diff(a.splitlines(1), b.splitlines(1), n=1))[:30]))
    for f in new.glob('*'):
        if not (base / f.name).exists():
            print('EXTRA', f.name)
            bad += 1
    print('OK: 화면 동일' if not bad else '차이 %d건' % bad)
    return 1 if bad else 0


if __name__ == '__main__':
    if sys.argv[1] == '--compare':
        sys.exit(compare(Path(sys.argv[2]), Path(sys.argv[3])))
    snapshot(Path(sys.argv[1]))

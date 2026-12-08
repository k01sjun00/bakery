"""단계별 검증 스크립트 (safe-incremental / ui-freeze 규칙의 테스트 방법 구현).

사용법:
    python scripts/verify.py --stage 1
    python scripts/verify.py --stage 7 [--baseline <스냅샷 디렉터리>] [--skip-tests]

모든 검사는 개발 DB의 사본으로 실행한다. 원본 DB(bakerydemodb)는 건드리지 않는다.
검사가 하나라도 실패하면 종료 코드 1을 반환한다.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
PORT = 8765
FROZEN_PATHS = ['bakerydemo/templates', 'bakerydemo/static', 'bakerydemo/base/fixtures']
RESULTS = []


def run(cmd, env=None, cwd=ROOT):
    e = dict(os.environ)
    e['PYTHONIOENCODING'] = 'utf-8'
    e['PYTHONUTF8'] = '1'
    if env:
        e.update(env)
    p = subprocess.run(cmd, cwd=cwd, env=e, capture_output=True)
    return p.returncode, (p.stdout + p.stderr).decode('utf-8', 'replace')


def record(name, ok, detail=''):
    RESULTS.append((name, ok, detail))
    print('[%s] %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + detail) if detail else ''), flush=True)


def tail(text, n=8):
    return '\n'.join(text.strip().splitlines()[-n:])


def make_workdir():
    """DB 사본과 임시 설정 모듈을 만든다."""
    tmp = Path(tempfile.mkdtemp(prefix='bakerydemo-verify-'))
    shutil.copy(ROOT / 'bakerydemodb', tmp / 'db.sqlite3')
    (tmp / 'verify_settings.py').write_text(
        'from bakerydemo.settings.dev import *  # noqa\n'
        'DATABASES["default"]["NAME"] = r"%s"\n' % (tmp / 'db.sqlite3'), encoding='utf-8')
    env = {
        'PYTHONPATH': str(tmp) + os.pathsep + str(ROOT),
        'DJANGO_SETTINGS_MODULE': 'verify_settings',
    }
    return tmp, env


def check_django(env):
    rc, out = run([PY, 'manage.py', 'check'], env)
    record('manage.py check', rc == 0 and 'no issues' in out, 'System check: no issues')


def check_migrations(env):
    rc, out = run([PY, 'manage.py', 'makemigrations', '--check', '--dry-run'], env)
    record('makemigrations --check', rc == 0, '' if rc == 0 else tail(out))


def check_migrate_copy(env):
    rc, out = run([PY, 'manage.py', 'migrate', '--noinput'], env)
    record('DB 사본 마이그레이션', rc == 0, '' if rc == 0 else tail(out))


def check_tests(env):
    rc, out = run([PY, 'manage.py', 'test'], env)
    m = re.search(r'Ran (\d+) tests?', out)
    n = m.group(1) if m else '?'
    record('단위·스모크·관리자 테스트', rc == 0 and bool(m), '%s개 실행' % n if rc == 0 else tail(out, 15))


def check_flake8():
    rc, out = run([PY, '-m', 'flake8', '--exclude', '.venv,migrations,__pycache__', '.'])
    record('flake8', rc == 0, '' if rc == 0 else tail(out, 10))


def check_frozen():
    rc, out = run(['git', 'diff', '--name-only', 'legacy-start', '--'] + FROZEN_PATHS)
    changed = [line for line in out.splitlines() if line.strip()]
    record('화면 불변 파일(templates·static·fixtures)', rc == 0 and not changed,
           '' if not changed else '변경됨: ' + ', '.join(changed[:5]))


def check_snapshot(env, baseline, tmp):
    if not baseline.exists():
        record('스냅샷 비교', False, '기준 스냅샷 없음: %s' % baseline)
        return
    new = tmp / 'snapshot'
    rc, out = run([PY, 'scripts/snapshot_pages.py', str(new)], env)
    if rc != 0:
        record('스냅샷 비교', False, tail(out))
        return
    rc, out = run([PY, 'scripts/snapshot_pages.py', '--compare', str(baseline), str(new)])
    record('스냅샷 비교(기준선 대비)', rc == 0, tail(out, 1) if rc == 0 else tail(out, 20))


def fetch(url):
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, ''
    except Exception as e:  # noqa
        return 0, str(e)


def check_live_web(env, baseline):
    """DB 사본으로 실제 서버를 띄워 전 페이지와 이미지·CSS·JS를 요청한다."""
    paths = []
    status_file = baseline / '_status.txt'
    if status_file.exists():
        paths = [line.split(' ', 1)[1] for line in status_file.read_text(encoding='utf-8').splitlines()]
    paths = paths or ['/']
    e = dict(os.environ)
    e.update(env)
    e['PYTHONIOENCODING'] = 'utf-8'
    srv = subprocess.Popen([PY, 'manage.py', 'runserver', '127.0.0.1:%d' % PORT, '--noreload'],
                           cwd=ROOT, env=e, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = 'http://127.0.0.1:%d' % PORT
    try:
        for _ in range(60):
            if fetch(base + '/')[0] == 200:
                break
            time.sleep(1)
        else:
            record('실제 웹 서버 기동', False, '서버가 응답하지 않음')
            return
        record('실제 웹 서버 기동', True, base)
        bad, assets = [], set()
        for p in paths:
            code, body = fetch(base + p)
            if code != 200 or 'Traceback' in body or 'Server Error' in body:
                bad.append('%s -> %s' % (p, code))
                continue
            for a in re.findall(r'(?:src|href)="(/(?:static|media)/[^"]+)"', body):
                assets.add(a)
        record('실제 웹: 전 페이지 200(%d개)' % len(paths), not bad, '; '.join(bad[:5]))
        broken = [a for a in sorted(assets) if fetch(base + a)[0] != 200]
        record('실제 웹: 이미지·CSS·JS 링크(%d개)' % len(assets), not broken, '; '.join(broken[:5]))
        code, _ = fetch(base + '/admin/login/')
        record('실제 웹: 관리자 로그인 화면', code == 200, str(code))
    finally:
        srv.terminate()
        try:
            srv.wait(10)
        except subprocess.TimeoutExpired:
            srv.kill()


def check_removed_api():
    """7단계: 제거 예정 API 잔존 검사."""
    hits = []
    for f in (ROOT / 'bakerydemo').rglob('*.py'):
        if f.name == 'tests.py':  # 두 버전 모두 지원하는 import 폴백이 있다
            continue
        text = f.read_text(encoding='utf-8', errors='replace')
        if re.search(r'\bwagtail\.core\b', text) or "'wagtail.core'" in text:
            hits.append(str(f.relative_to(ROOT)))
    record('제거 예정 API 잔존 없음(wagtail.core)', not hits, '%d개 파일' % len(hits) if hits else '')


def versions(env):
    rc, out = run([PY, '-c', 'import django, wagtail; print(django.get_version(), wagtail.__version__)'], env)
    print('버전: Django / Wagtail =', out.strip().splitlines()[-1] if out.strip() else '?')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', type=int, choices=[1, 7], required=True)
    ap.add_argument('--baseline', default=str(ROOT / 'scripts' / 'baseline'))
    ap.add_argument('--skip-tests', action='store_true', help='단위 테스트 생략(디버깅용, 완료 판정 불가)')
    args = ap.parse_args()
    baseline = Path(args.baseline)

    tmp, env = make_workdir()
    try:
        print('== 단계 %d 검증 ==' % args.stage)
        versions(env)
        check_django(env)
        check_migrations(env)
        if args.stage == 7:
            check_migrate_copy(env)
            check_removed_api()
        if not args.skip_tests:
            check_tests(env)
        check_flake8()
        check_frozen()
        check_snapshot(env, baseline, tmp)
        check_live_web(env, baseline)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # 최종 목표 상태(정보 제공용, 통과 판정과 무관): 단계마다 개선 여부를 확인한다.
    print()
    print(run([PY, 'scripts/goal_status.py'], env)[1].strip())

    failed = [r for r in RESULTS if not r[1]]
    print('\n결과: %d/%d 통과' % (len(RESULTS) - len(failed), len(RESULTS)))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())

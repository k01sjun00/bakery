"""최종 목표 상태 점검 (단계 완료 후 개선 여부 확인용).

사용법:
    python scripts/goal_status.py

현재 환경과 저장소가 최종 목표에 얼마나 도달했는지 항목별로 보여 준다.
정보 제공용이므로 목표에 못 미쳐도 종료 코드는 0이다(단계 통과 여부와 무관).
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC_JS = ROOT / 'bakerydemo' / 'static' / 'js'
BASE_HTML = ROOT / 'bakerydemo' / 'templates' / 'base.html'

# (항목, 목표 설명)
TARGETS = {
    'python': 'Python 3.12 이상 (Wagtail 8.1은 3.11 이상, Django 6은 3.12 이상)',
    'django': 'Django 5.2 이상 (Wagtail 8.1 요구 사항)',
    'wagtail': 'Wagtail 8.1 이상',
    'jquery': 'jQuery 3.5 이상이거나 사용하지 않음',
    'bootstrapjs': 'Bootstrap 3 JS 제거 (모바일 메뉴가 jQuery·bootstrap.js에 기대지 않음)',
    'shims': 'IE8용 html5shiv·respond 제거',
    'fontawesome': 'FontAwesome 글꼴 현재 방식 유지 (사용자 결정)',
}


def version_tuple(text):
    return tuple(int(x) for x in re.findall(r'\d+', text)[:3])


def read_state():
    state = {}
    state['python'] = '%d.%d.%d' % sys.version_info[:3]
    try:
        import django
        state['django'] = django.get_version()
    except ImportError:
        state['django'] = '미설치'
    try:
        import wagtail
        state['wagtail'] = wagtail.__version__
    except ImportError:
        state['wagtail'] = '미설치'

    jq = [p.name for p in STATIC_JS.glob('jquery*.js')]
    m = re.search(r'jquery-(\d+\.\d+\.\d+)', jq[0]) if jq else None
    state['jquery'] = m.group(1) if m else ('없음' if not jq else jq[0])

    bs = STATIC_JS / 'bootstrap.min.js'
    if bs.exists():
        m = re.search(r'Bootstrap v(\d+\.\d+\.\d+)', bs.read_text(encoding='utf-8', errors='replace')[:400])
        state['bootstrapjs'] = m.group(1) if m else '있음(버전 불명)'
    else:
        state['bootstrapjs'] = '없음'

    shims = [n for n in ('html5shiv.min.js', 'respond.min.js') if (STATIC_JS / n).exists()]
    state['shims'] = ', '.join(shims) if shims else '없음'

    # 7단계에서 패키지를 로컬 앱(bakerydemo/fontawesome)으로 옮겼다. 같은 정적 경로의 CSS가 있으면 유지된 것이다.
    fa = ROOT / 'bakerydemo' / 'fontawesome' / 'static' / 'wagtailfontawesome' / 'css' / 'fontawesome.css'
    state['fontawesome'] = 'FontAwesome 글꼴 사용(로컬 앱)' if fa.exists() else '사용 안 함'
    return state


def judge(state):
    def ge(value, minimum):
        try:
            return version_tuple(value) >= minimum
        except Exception:
            return False
    html = BASE_HTML.read_text(encoding='utf-8') if BASE_HTML.exists() else ''
    return {
        'python': ge(state['python'], (3, 12)),
        'django': ge(state['django'], (5, 2)),
        'wagtail': ge(state['wagtail'], (8, 1)),
        'jquery': state['jquery'] == '없음' or ge(state['jquery'], (3, 5)),
        'bootstrapjs': state['bootstrapjs'] == '없음' and 'jquery' not in html.lower(),
        'shims': state['shims'] == '없음',
        'fontawesome': state['fontawesome'] != '사용 안 함',
    }


def main():
    state = read_state()
    result = judge(state)
    done = 0
    print('== 최종 목표 상태 ==')
    for key, goal in TARGETS.items():
        mark = {True: '달성', False: '미달', None: '미정'}[result[key]]
        done += result[key] is True
        print('[%s] %-12s 현재: %-28s 목표: %s' % (mark, key, state[key], goal))
    print('달성 %d/%d' % (done, len(TARGETS)))
    return 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main())

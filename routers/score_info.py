# ─────────────────────────────────────────────────────────────
# 점수 자세히 보기 API — 담당: 병윤
#   GET /score-info     메인 화면 "자세히 보기" 탭: 점수 판단 기준·가중치·설문·표본 수·통계
#     weights[].basis     : 기준 점수 출처 ('선행연구' = 5점 고정 / '설문' = 설문 평균)
#     weights[].surveyMean: 설문 평균 (선행연구 항목도 참고로 그대로 보여 줌)
#
#   - 모든 가게에 공통인 내용 (가게별 내용은 /store/{id} 의 score)
#   - 가중치·제외 항목·반복 배수는 build/grade.py 의 값을 그대로 씀 (숫자를 두 군데 적지 않음)
#   - 표본 수·통계는 DB 를 읽어서 계산 → DB 를 다시 만들면 자동으로 바뀜
#   - 평균·백분위 비교 기준 (11-29 팀 결정): 서비스 14개 구에서 점수가 산출된 모든 가게 (서비스 범위와 맞춤)
#     백분위 계산은 build/build_scores.py, 평균은 여기서 같은 가게들로 계산
#   - 응답 키는 영어 camelCase, 값은 한글
# ─────────────────────────────────────────────────────────────
import statistics
import sys
from pathlib import Path

from fastapi import APIRouter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'build'))   # build/grade.py 를 불러오기 위해
from grade import EXCLUDED, PAPER, PAPER_TOP, REPEAT, WEIGHTS              # noqa: E402
from db import START, has_table, query                                     # noqa: E402

router = APIRouter(tags=['점수 자세히 보기 (병윤)'])

BASIS = '서비스 14개 구에서 점수가 산출된 모든 가게'      # 평균·백분위 비교 기준 (11-29 팀 결정)
OPEN = '영업/정상'

# 소비자 설문 파트 A (2026-11-24 ~ 11-27, 응답 80명, 1~5점) — 문항과 응답 점수 합계
#   설문 평균 = 합계 ÷ 80. 기준 점수(선행연구 3개는 5점, 나머지는 이 평균)를 민맥스 1~10 으로 바꾼 값이 grade.py 의 WEIGHTS
RESPONDENTS = 80
SURVEY = {
    '이물: 금속·유리 등': ('A1', 361),
    '이물: 비닐·플라스틱·머리카락·벌레 등': ('A2', 349),
    '이물: 재질 미확인': ('A3', 327),
    '소비·유통기한 경과': ('A4', 351),
    '음식 재사용': ('A5', 373),
    '위생적 취급 위반': ('A6', 341),
    '무표시·무신고 식품 사용': ('A7', 315),
    '위해식품·기준규격 부적합': ('A8', 355),
    '부패·변질·보관 온도': ('A9', 338),
    '조리장 위생불량·불결': ('A10', 321),
    '해충·설치류': ('A11', 374),
    '동물 출입': ('A12', 262),
    '폐기물 용기': ('A13', 284),
    '건강진단 미실시': ('A14', 243),
    '위생모·마스크·위생복': ('A15', 241),
}

CRITERIA = [
    {'title': '대상 기록', 'description': f'서비스 14개 구의 영업 중인 가게가 {START} 이후 받은 위생 관련 행정처분'},
    {'title': '점수에서 빼는 기록', 'description': ', '.join(sorted(EXCLUDED)) + ' (기록으로는 보여주지만 점수에는 넣지 않음)'},
    {'title': '가게 점수', 'description': '위반 종류마다 가중치를 한 번씩 더함. 높을수록 위생 수준이 좋지 않은 방향이며 상한은 없음'},
    {'title': '반복 위반', 'description': f'같은 종류의 위반을 서로 다른 날 2번 이상 받으면 그 종류의 가중치 ×{REPEAT} (3번 이상이어도 ×{REPEAT})'},
    {'title': '가중치', 'description': '부패·변질·보관 온도, 음식 재사용, 이물(금속·유리 등)은 선행연구에서 식중독·직접 오염 위험이 큰 '
                                    '위반으로 본 것을 참고해 5점(최고)으로 두고, 나머지는 소비자 설문에서 "얼마나 꺼려지는지"(1~5점)를 '
                                    '물은 평균을 씀. 이 기준 점수를 1~10점으로 바꾼 값'},
    {'title': '평균·백분위 비교', 'description': '서비스 14개 구에서 점수가 산출된 모든 가게끼리 비교. 평균 대비 + 면 평균보다 나쁜 방향, '
                                          '백분위 100 = 가장 나쁨. 점수가 없는 가게는 넣지 않음'},
    {'title': '자료 범위 차이', 'description': '7개 구는 과태료까지, 관악구는 시정명령 이상, 나머지 6개 구는 영업정지 이상 자료만 있어 '
                                        '구마다 잡히는 위반의 종류가 다름 (자료 범위·출처 안내 참고)'},
    {'title': '참고', 'description': '확보된 과거 기록으로 계산한 참고 정보이며 공식 위생등급과 다름. 점수가 없다고 위생 상태가 양호하다는 뜻은 아님'},
]

WEIGHT_FORMULA = '가중치 = 1 + 9 × (기준 점수 − 최솟값) ÷ (최댓값 − 최솟값)  (기준 점수: 선행연구 3개는 5점, 나머지는 설문 평균)'


def compared_scores():
    """평균 비교 대상 가게들의 점수 목록 (서비스 14개 구에서 점수가 산출된 모든 가게). scores 표가 없으면 []"""
    if not has_table('scores'):
        return []
    return [r['score'] for r in query('''
        SELECT sc.점수 AS score FROM scores sc
        JOIN stores s ON s.관리번호 = sc.관리번호
        JOIN coverage c ON c.구 = s.구''')]


def compared_average():
    """비교 대상 평균 점수 (소수 둘째 자리). 비교 대상이 없으면 None — 가게 상세(store.py)도 이 값을 씀"""
    scores = compared_scores()
    return round(statistics.mean(scores), 2) if scores else None


@router.get('/score-info')
def score_info():
    """응답 예:
    {'criteria': [{'title': '대상 기록', 'description': '...'}, ...],
     'weightFormula': '가중치 = 1 + 9 × ...',
     'weights': [{'reason': '부패·변질·보관 온도', 'question': 'A9', 'surveyMean': 4.225,
                  'basis': '선행연구', 'baseScore': 5.0, 'weight': 10.0}, ...],
     'excluded': ['시설기준 위반(내용 불명)', '위생교육 미이수'],
     'survey': {'respondents': 80, 'period': '2026-11-24 ~ 2026-11-27', 'scale': '...'},
     'sample': {'openStores': 72091, 'recordsUsed': 735, 'scoredStores': 667, 'comparedStores': 667},
     'stats': {'basis': '서비스 14개 구에서 점수가 산출된 모든 가게', 'storeCount': 667,
               'average': 6.15, 'median': 6.82, 'min': 1.0, 'max': 41.94}}"""
    weights = sorted(
        ({'reason': k, 'question': SURVEY[k][0], 'surveyMean': round(SURVEY[k][1] / RESPONDENTS, 3),
          'basis': '선행연구' if k in PAPER else '설문',
          'baseScore': PAPER_TOP if k in PAPER else round(SURVEY[k][1] / RESPONDENTS, 3), 'weight': w}
         for k, w in WEIGHTS.items()),
        key=lambda x: (-x['weight'], x['reason']))

    open_stores = query('''SELECT COUNT(*) AS n FROM stores s JOIN coverage c ON c.구 = s.구
                           WHERE s.영업상태 = ?''', (OPEN,))[0]['n']
    records_used = 0
    if has_table('violations'):
        excluded = sorted(EXCLUDED)
        records_used = query(f'''
            SELECT COUNT(*) AS n FROM violations v
            JOIN stores s ON s.관리번호 = v.관리번호 JOIN coverage c ON c.구 = s.구
            WHERE v.위생 = 1 AND v.처분일 >= ? AND s.영업상태 = ?
              AND v.소분류 NOT IN ({",".join("?" * len(excluded))})''', (START, OPEN, *excluded))[0]['n']
    scored = query('SELECT COUNT(*) AS n FROM scores')[0]['n'] if has_table('scores') else 0

    compared = compared_scores()
    stats = None
    if compared:
        stats = {'basis': BASIS, 'storeCount': len(compared),
                 'average': round(statistics.mean(compared), 2), 'median': round(statistics.median(compared), 2),
                 'min': min(compared), 'max': max(compared)}

    return {
        'criteria': CRITERIA,
        'weightFormula': WEIGHT_FORMULA,
        'weights': weights,
        'excluded': sorted(EXCLUDED),
        'survey': {'respondents': RESPONDENTS, 'period': '2026-11-24 ~ 2026-11-27',
                   'scale': '1점(전혀 꺼려지지 않음) ~ 5점(절대 주문 안 함)'},
        'sample': {'openStores': open_stores, 'recordsUsed': records_used, 'scoredStores': scored,
                   'comparedStores': len(compared)},
        'stats': stats,
    }

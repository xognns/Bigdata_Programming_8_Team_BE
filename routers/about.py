# ─────────────────────────────────────────────────────────────
# 자료 범위·출처 안내 API — 담당: 혜승  (노션 INFO-001)
#   GET /about
#
# 정해진 규칙 (정책 POL-INF-01, POL-INF-02, 요구사항 INF-001, INF-002)
#   - 구별 자료 범위: DB 의 coverage 표 (구, 자료범위, 설명, 시작, 끝)
#       자료범위 = '전체' / '과태료 미제공' / '영업정지 이상만'
#       시작·끝 = 그 구에서 확보한 처분일의 처음·마지막 날
#   - 제공 기관: 각 구청(정보공개청구), 식품의약품안전처(행정처분 공개, 위생등급), 행정안전부(인허가)
#   - 수집 시점: 2026-11 (자동 갱신 안 함)
#   - 안내 문구: 기록 없음의 의미, 점수의 의미, 오래된 기록의 한계
#   - 응답 키는 영어 camelCase (가게 상세 API 와 같은 형식), 값은 한글 그대로
# ─────────────────────────────────────────────────────────────
from fastapi import APIRouter
from db import query, START

router = APIRouter(tags=['안내 (혜승)'])

COLLECTED_AT = '2026-11'

SOURCES = [
    {'data': '음식점 명부(인허가)', 'provider': '행정안전부', 'method': '지방행정 인허가 데이터(LOCALDATA)'},
    {'data': '위반 기록', 'provider': '각 구청', 'method': '정보공개청구'},
    {'data': '위반 기록', 'provider': '식품의약품안전처', 'method': '행정처분 공개 자료(I2630)'},
    {'data': '위생등급', 'provider': '식품의약품안전처', 'method': '위생등급 지정 현황'},
]

NOTICES = [
    '기록 없음은 위반 없음이나 현재 위생 상태가 양호하다는 뜻이 아닙니다.',
    '과거 기록은 현재 위생 상태를 그대로 나타내지 않습니다.',
    '자체 점수는 확보된 과거 기록으로 계산한 참고 정보이며 공식 위생등급과 다릅니다. '
    '점수가 높을수록 위생 수준이 좋지 않은 방향입니다.',
    '구마다 확보한 자료의 범위가 달라, 같은 위반이라도 구에 따라 기록이 없을 수 있습니다.',
    f'위반 기록은 처분일 {START} 이후 위생 관련 기록만 보여줍니다.',
    f'자료는 {COLLECTED_AT}에 수집했으며 자동으로 갱신되지 않아 최신 상태가 아닐 수 있습니다.',
]


@router.get('/about')
def about():
    """응답 예:
    {'coverage': [{'gu': '강동구', 'coverage': '전체', 'note': '...', 'startDate': '2024-01-06', 'endDate': '2026-11-11'}, ...],
     'sources': [{'data': '위반 기록', 'provider': '각 구청', 'method': '정보공개청구'}, ...],
     'collectedAt': '2026-11', 'notices': ['기록 없음은 ...', ...]}"""
    coverage = query('''
        SELECT 구 AS gu, 자료범위 AS coverage, 설명 AS note, 시작 AS startDate, 끝 AS endDate
        FROM coverage
        ORDER BY CASE 자료범위 WHEN '전체' THEN 0 WHEN '과태료 미제공' THEN 1 ELSE 2 END, 구''')
    return {
        'coverage': coverage,
        'sources': SOURCES,
        'collectedAt': COLLECTED_AT,
        'notices': NOTICES,
    }

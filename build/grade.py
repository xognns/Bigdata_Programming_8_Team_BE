# ─────────────────────────────────────────────────────────────
# 점수 계산 규칙 — 담당: 준혁
#   DB를 읽지 않는 순수 계산 함수만 둔다 (build_scores.py 가 불러서 씀, 테스트하기 쉬움)
#
#   가게 점수 = Σ (소분류 가중치 × 반복 배수)
#     - 가중치    : 소비자 설문 파트 A 평균 (아래 WEIGHTS)
#     - 반복 배수 : 같은 소분류가 서로 다른 날 2회 이상이면 ×2 (3회 이상이어도 ×2)
#   점수가 높을수록 위생 수준이 좋지 않은 방향 (정책정의서 POL-SCR-01)
#   근거: 노션 진행상황 「위생 등급 총정리 — 분류 · 설문 · 점수 계산」
# ─────────────────────────────────────────────────────────────

# 소분류별 가중치 (0~10점). 설문이 끝나면 A1~A15 평균을 여기에 넣는다.
#   ⚠️ None 이 하나라도 남아 있으면 build_scores.py 는 멈춘다 (가짜 점수가 DB에 들어가지 않게)
#   소분류 이름은 build/classify5.py · build_db.py 가 violations.소분류 에 넣는 이름과 똑같아야 한다
WEIGHTS = {
    '이물: 금속·유리 등': None,                       # A1
    '이물: 비닐·플라스틱·머리카락·벌레 등': None,     # A2
    '이물: 재질 미확인': None,                        # A3
    '소비·유통기한 경과': None,                       # A4
    '음식 재사용': None,                              # A5
    '위생적 취급 위반': None,                         # A6
    '무표시·무신고 식품 사용': None,                  # A7
    '위해식품·기준규격 부적합': None,                 # A8
    '부패·변질·보관 온도': None,                      # A9
    '조리장 위생불량·불결': None,                     # A10
    '해충·설치류': None,                              # A11
    '동물 출입': None,                                # A12
    '폐기물 용기': None,                              # A13
    '건강진단 미실시': None,                          # A14
    '위생모·마스크·위생복': None,                     # A15
}

# 위생 관련이지만 점수에서는 빼고 기록에만 표시하는 소분류
#   위생교육: 대부분 이수 기한을 넘긴 행정 위반 / 시설기준: 내용을 알 수 없음
EXCLUDED = {'위생교육 미이수', '시설기준 위반(내용 불명)'}

REPEAT = 2            # 같은 위반을 다른 날 2회 이상 → ×2 (선행연구 2009)
WARNING = 7           # 7점 이상 경고
CAUTION = 4           # 4점 이상 주의, 그 아래 관심


def missing_weights(weights=None):
    """아직 값이 없는(None) 소분류 이름 목록. 비어 있으면 계산해도 된다."""
    weights = WEIGHTS if weights is None else weights
    return [name for name, w in weights.items() if w is None]


def store_score(records, weights=None):
    """가게 한 곳의 점수.
    records: [(소분류, 처분일), ...]  예: [('폐기물 용기', '2025-04-01'), ...]
    점수 대상 위반이 하나도 없으면 None (기록 없음 ≠ 0점).
    모르는 소분류가 들어오면 조용히 빼지 않고 ValueError (분류가 새로 생기면 바로 알 수 있게)."""
    weights = WEIGHTS if weights is None else weights
    days = {}                                        # 소분류 → 처분일 집합 (같은 날 중복 기록은 1회로 봄)
    for 소분류, 처분일 in records:
        if 소분류 in EXCLUDED:
            continue
        if 소분류 not in weights:
            raise ValueError(f'가중치가 없는 소분류: {소분류}')
        days.setdefault(소분류, set()).add(처분일)
    if not days:
        return None
    total = 0
    for 소분류, 날짜들 in days.items():
        if weights[소분류] is None:
            raise ValueError(f'가중치가 아직 비어 있음: {소분류}')
        total += weights[소분류] * (REPEAT if len(날짜들) >= 2 else 1)
    return round(total, 2)


def label(score):
    """점수 → 화면 등급. 7점 이상 경고 / 4점 이상 주의 / 그 아래 관심 / 점수 없음(None)은 None"""
    if score is None:
        return None
    return '경고' if score >= WARNING else '주의' if score >= CAUTION else '관심'


def percentiles(scores):
    """{가게: 점수} → {가게: 백분위}.
    백분위 = 비교 대상 가게 중 '점수가 이 가게 이하인 가게'의 비율(%), 소수 첫째 자리.
    점수가 가장 높은(가장 나쁜) 가게가 100, 같은 점수는 같은 백분위.
    ⚠️ 어떤 가게끼리 비교할지는 부르는 쪽(build_scores.py)이 정해서 넘긴다."""
    ordered = sorted(scores.values())
    n = len(ordered)
    at_or_below = {}                                 # 점수 → 그 점수 이하인 가게 수
    for i, s in enumerate(ordered, 1):
        at_or_below[s] = i
    return {store: round(100 * at_or_below[s] / n, 1) for store, s in scores.items()}

# ─────────────────────────────────────────────────────────────
# 가게 상세 API — 담당: 병윤  (노션 STORE-001)
#   GET /store/{관리번호}
#   기본정보 + 자료 범위 + 점수 + 위반 기록 + 좋은 기록을 한 번에 돌려준다.
#   (같은 주방 상호는 혜승의 /store/{관리번호}/kitchen 에서 따로 받음)
#
#   응답 키는 영어 camelCase (노션 API 명세 예시 형식), 값은 한글 그대로
# ─────────────────────────────────────────────────────────────
from fastapi import APIRouter, HTTPException
from db import query, has_table, START
from score_status import score_status
from routers.score_info import compared_average

router = APIRouter(tags=['가게 상세 (병윤)'])


@router.get('/store/{store_id}')       # 주소 안의 변수 이름은 영어만 가능 (한글이면 404)
def store(store_id: str):
    # 1) 기본정보 + 이 구의 자료 범위 (coverage 에 없는 구 = 서비스 지역 아님)
    info = query('''
        SELECT s.관리번호 AS storeId, s.사업장명 AS name, s.업태 AS businessType, s.구 AS gu,
               s.도로명주소 AS roadAddress, s.지번주소 AS lotAddress, s.영업상태 AS status,
               s.lat AS lat, s.lng AS lng,                 -- 지도용 위도·경도 (없으면 null, build_coords.py)
               c.자료범위 AS coverage, c.설명 AS coverageNote
        FROM stores s JOIN coverage c ON c.구 = s.구
        WHERE s.관리번호 = ?''', (store_id,))
    if not info:
        raise HTTPException(404, '해당 상호가 없습니다.')

    # 2) 위반 기록: 위생 관련 + 2024-01-01 이후, 최근 순
    #    nth = 같은 사유로 몇 번째 걸렸는지 (처분일 순서)
    #    ⚠️ 원문(위반내용 원문)은 절대 내보내지 않음 (개인정보가 섞일 수 있음)
    violations = query('''
        SELECT 처분일 AS date, 처분 AS action, 소분류 AS reason, 출처 AS source,
               ROW_NUMBER() OVER (PARTITION BY 소분류 ORDER BY 처분일) AS nth
        FROM violations
        WHERE 관리번호 = ? AND 위생 = 1 AND 처분일 >= ?
        ORDER BY 처분일 DESC''', (store_id, START)) if has_table('violations') else []

    # 3) 점수: 준혁의 scores 표 (설문 끝나고 생김). 아직 없거나 기록이 없으면 None
    score = None
    evaluated = False
    if has_table('scores') and has_table('score_evaluated'):
        evaluated = bool(query('SELECT 1 FROM score_evaluated WHERE 관리번호 = ?', (store_id,)))
    if evaluated:
        s = query('SELECT 점수 AS score, 백분위 AS percentile FROM scores WHERE 관리번호 = ?',
                  (store_id,))
        score = s[0] if s else None

    # 3-1) 평균 대비: 백분위와 같은 비교 대상('전체' 구 점수 있는 가게)의 평균과 차이
    #      diff = 이 가게 점수 − 평균 (점수는 높을수록 나쁨 → + 면 평균보다 나쁨)
    #      '전체'가 아닌 구는 비교하지 않음 → null (백분위와 같음)
    if score:
        average = compared_average() if info[0]['coverage'] == '전체' else None
        score['average'] = average
        score['diff'] = round(score['score'] - average, 2) if average is not None else None

    # 4) 좋은 기록: 아직 유효한 것만 보냄 (11-27 팀 결정: 만료된 위생등급은 안 보여줌)
    #    유효 = 만료일이 없거나 오늘 이후. 지정일·만료일도 같이 보냄 (태훈형 추가)
    good = query('''
        SELECT 종류 AS kind, 등급 AS grade, 지정일 AS startDate, 만료일 AS endDate
        FROM good_records
        WHERE 관리번호 = ? AND (만료일 IS NULL OR 만료일 >= date('now'))''', (store_id,)) if has_table('good_records') else []

    # 자료 수집·연결이 완료됐는지 가게별 근거가 없으므로 빈 목록은 미확인으로 표시한다.
    # 신고는 가게와 종류 단위로만 연결되며 신고 표가 없으면 검토 여부도 미확인이다.
    review = {'storeLink': None, 'violations': None, 'certifications': None}
    if has_table('reports'):
        pending = {r['kind'] for r in query(
            "SELECT DISTINCT 종류 AS kind FROM reports WHERE 관리번호 = ? AND 상태 = '검토 중'",
            (store_id,))}
        review = {
            'storeLink': '상호 연결' in pending,
            'violations': '위반 기록' in pending,
            'certifications': '인증 정보' in pending,
        }

    return {
        'store': info[0],
        'score': score,           # {'score': 9.12, 'percentile': 92.0, 'average': 5.81, 'diff': 3.31} 또는 None
        'scoreStatus': score_status(score['score'] if score else None, info[0]['coverage'], evaluated),
        'hasHistory': bool(violations),                   # 위반 기록이 1건이라도 있으면 true
        'violations': violations,
        'violationStatus': 'HAS_RECORD' if violations else 'UNVERIFIED',
        'goodRecords': good,
        'certificationStatus': 'HAS_RECORD' if good else 'UNVERIFIED',
        'reviewPending': review,
        'notice': '기록 없음은 위반 없음이나 현재 위생 상태가 양호하다는 뜻이 아닙니다. '
                  '점수는 확보된 과거 기록으로 계산한 참고 정보입니다.',
    }

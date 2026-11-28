# ─────────────────────────────────────────────────────────────
# 검색 API — 담당: 병윤  (노션 SEARCH-001)
#   GET /search?gu=강동구&q=김밥     검색 결과 목록 (목록 + 지도에 표시)
#
# 정해진 규칙 (노션 정책정의서·요구사항, 11-26 팀 결정)
#   - 서비스 14개 구만 (db.service_gu()). 다른 구면 400
#   - 영업 중인 가게만 (폐업 제외)
#   - 상호에 검색어가 "포함"된 가게, 상호가 검색어와 "정확히 같은" 가게를 맨 위로, 나머지는 가나다순
#   - 결과 개수 제한 없음
#   - 검색어 앞뒤 공백은 지우고 검색
#   - 결과 없으면 빈 목록 [] → 프론트가 "해당 상호가 없습니다." 를 띄움
#   - 지도 표시용 위도·경도 lat·lng (build/build_coords.py 가 채움). 좌표가 없는 가게는 null
#   - 응답 키는 영어 camelCase (노션 API 명세 예시 형식)
#   - 값은 꼭 ? 로 넘기기 (SQL 인젝션 방지)
# ─────────────────────────────────────────────────────────────
from fastapi import APIRouter, HTTPException, Query
from db import query, has_table, service_gu
from score_status import score_status

router = APIRouter()

# 점수 표(scores)는 준혁이 설문 끝나고 만듦 → 표가 있을 때만 붙이고, 없으면 score 는 null
WITH_SCORE = '''
    SELECT s.관리번호 AS storeId, s.사업장명 AS name, s.도로명주소 AS roadAddress,
           s.영업상태 AS status, s.lat AS lat, s.lng AS lng, sc.점수 AS score, c.자료범위 AS coverage,
           e.관리번호 IS NOT NULL AS evaluated
    FROM stores s LEFT JOIN scores sc ON sc.관리번호 = s.관리번호
    JOIN coverage c ON c.구 = s.구
    LEFT JOIN score_evaluated e ON e.관리번호 = s.관리번호
    WHERE s.구 = ? AND s.영업상태 = '영업/정상' AND s.사업장명 LIKE ?
    ORDER BY s.사업장명 = ? DESC, s.사업장명'''

NO_SCORE = '''
    SELECT s.관리번호 AS storeId, s.사업장명 AS name, s.도로명주소 AS roadAddress,
           s.영업상태 AS status, s.lat AS lat, s.lng AS lng, NULL AS score
    FROM stores s
    WHERE s.구 = ? AND s.영업상태 = '영업/정상' AND s.사업장명 LIKE ?
    ORDER BY s.사업장명 = ? DESC, s.사업장명'''


@router.get('/search', tags=['검색 (병윤)'])
def search(gu: str, q: str = Query(min_length=1)):      # gu·q 가 없거나 q 가 빈 글자면 FastAPI 가 422
    """응답 예:
    [{'storeId': '3240000-101-2019-00012', 'name': '○○김밥', 'roadAddress': '서울특별시 강동구 ...',
      'status': '영업/정상', 'lat': 37.530091, 'lng': 127.123688, 'score': None,
      'scoreStatus': 'NO_SCORABLE_RECORD'}, ...]"""
    # 1) 서비스 14개 구가 아니면 400
    if gu not in service_gu():
        raise HTTPException(400, '서비스 지역이 아닙니다.')

    # 2) 앞뒤 공백 지우기. 공백만 입력했으면 찾을 게 없으므로 빈 목록
    #    (그대로 두면 LIKE '%%' 가 되어 그 구의 가게가 전부 나옴)
    q = q.strip()
    if not q:
        return []

    # 3) 검색 (ORDER BY 사업장명 = ? DESC → 상호가 검색어와 똑같으면 1 이라 맨 위로)
    ready = has_table('scores') and has_table('score_evaluated')
    rows = query(WITH_SCORE if ready else NO_SCORE, (gu, f'%{q}%', q))
    for row in rows:
        evaluated = row.pop('evaluated', False)
        coverage = row.pop('coverage', None)
        if not evaluated:
            row['score'] = None
        row['scoreStatus'] = score_status(row['score'], coverage, evaluated)
    return rows

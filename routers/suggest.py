# ─────────────────────────────────────────────────────────────
# 검색어 추천 API — 담당: 준구  (노션 SEARCH-002)
#   GET /suggest?gu=강동구&q=김     검색창에 글자를 칠 때마다 보여 줄 추천 상호명
#
# 정해진 규칙 (노션 정책정의서·요구사항)
#   - 선택한 자치구 안에서, 상호에 검색어가 "포함"된 가게의 상호명을 추천
#   - 가나다순으로 최대 10개
#   - 같은 상호명이 여러 곳이어도 한 번만 (추천은 이름만 보여 주므로)
#   - 추천할 상호가 없으면 빈 목록 [] → 프론트가 추천 목록을 안 띄움
#   - 검색 API(/search)와 같은 기준: 서비스 14개 구만(다른 구면 400), 영업 중인 가게만
#   - 띄어쓰기는 무시하고 찾음: '가나 김밥' 을 쳐도 '가나김밥' 이, '엄마손' 을 쳐도 '엄마 손 칼국수' 가 추천됨
#     (추천으로 나가는 상호명은 DB 에 있는 그대로)
#   - 빈 글자·공백만이면 빈 목록 []
#   - 응답은 상호명 문자열 목록 (추천을 고르면 프론트가 그 이름으로 /search 를 부름)
#   - 값은 꼭 ? 로 넘기기 (SQL 인젝션 방지)
# ─────────────────────────────────────────────────────────────
from fastapi import APIRouter, HTTPException

from db import query, service_gu

router = APIRouter(tags=['검색 (준구)'])

LIMIT = 10


def like_pattern(q):
    """LIKE 에서 %, _ 는 '아무 글자'라는 특수 기호라서, 사용자가 친 그대로 찾도록 앞에 \\ 를 붙인다.
    (안 붙이면 '%' 한 글자만 쳐도 그 구의 모든 가게가 추천됨)"""
    for ch in ('\\', '%', '_'):
        q = q.replace(ch, '\\' + ch)
    return f'%{q}%'


@router.get('/suggest')
def suggest(gu: str, q: str):                # gu·q 가 없으면 FastAPI 가 422
    """응답 예: ['가나김밥', '김밥', '하나김밥']"""
    # 1) 서비스 14개 구가 아니면 400 (검색 API 와 같은 문구)
    if gu not in service_gu():
        raise HTTPException(400, '서비스 지역이 아닙니다.')

    # 2) 검색어의 띄어쓰기를 모두 지우기 ('가나 김밥' → '가나김밥').
    #    아직 아무것도 안 쳤거나 공백만 쳤으면 추천할 게 없으므로 빈 목록
    q = ''.join(q.split())
    if not q:
        return []

    # 3) 추천: 같은 이름은 한 번만(DISTINCT), 가나다순, 최대 10개
    #    REPLACE(사업장명, ' ', '') = 상호명에서도 띄어쓰기를 지우고 비교
    rows = query('''
        SELECT DISTINCT 사업장명 AS name
        FROM stores
        WHERE 구 = ? AND 영업상태 = '영업/정상'
          AND REPLACE(사업장명, ' ', '') LIKE ? ESCAPE '\\'
        ORDER BY 사업장명
        LIMIT ?''', (gu, like_pattern(q), LIMIT))
    return [r['name'] for r in rows]

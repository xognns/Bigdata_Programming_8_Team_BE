# ─────────────────────────────────────────────────────────────
# 검색 · 검색어 추천 API — 담당: 준구
#   GET /search?gu=강동구&q=김밥     검색 결과 목록 (목록 + 지도에 표시)
#   GET /suggest?gu=강동구&q=김밥    입력하는 동안 추천 상호
#
# 정해진 규칙 (노션 정책정의서·요구사항)
#   - 서비스 14개 구만 (db.service_gu()). 다른 구면 400
#   - 상호에 검색어가 "포함"된 가게 + "정확히 일치"하는 가게를 같이, 정확히 일치를 맨 위로
#   - 결과 없으면 프론트가 "해당 상호가 없습니다." 를 띄울 수 있게 빈 목록 []
#   - 추천은 가나다순
#   - 목록 칸: 관리번호, 상호, 도로명주소(지도 표시용), 점수(없으면 None)
#     점수는 준혁의 scores 표 (설문 후 생김) → db.has_table('scores') 로 있는지 확인
#   - 값은 꼭 ? 로 넘기기 (SQL 인젝션 방지)
#
# 참고 SQL (포함 검색):  SELECT ... FROM stores WHERE 구 = ? AND 사업장명 LIKE ?   ← 파라미터 (gu, f'%{q}%')
# 정확히 일치 먼저:      ORDER BY 사업장명 = ? DESC, ...
# ─────────────────────────────────────────────────────────────
from fastapi import APIRouter, HTTPException
from db import query, has_table, service_gu

router = APIRouter(tags=['검색 (준구)'])


@router.get('/search')
def search(gu: str, q: str):
    """응답 예:
    [{'관리번호': '3240000-101-2019-00012', '상호': '○○김밥', '도로명주소': '서울특별시 강동구 ...',
      '영업상태': '영업/정상', '점수': None}, ...]"""
    raise HTTPException(501, '아직 구현 전 (담당: 준구)')


@router.get('/suggest')
def suggest(gu: str, q: str):
    """응답 예: ['○○김밥', '○○김밥 천호점', ...]  (가나다순, 10개 정도)"""
    raise HTTPException(501, '아직 구현 전 (담당: 준구)')

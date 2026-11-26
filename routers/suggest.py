"""검색어 추천 API — 담당: 준구."""

from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["검색 (준구)"])


@router.get("/suggest")
def suggest(gu: str, q: str):
    """입력한 상호를 포함하는 추천 상호를 가나다순으로 최대 10개 반환한다."""
    raise HTTPException(501, "아직 구현 전 (담당: 준구)")

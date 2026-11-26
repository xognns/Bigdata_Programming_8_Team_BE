# ─────────────────────────────────────────────────────────────
# 오류 신고 API — 담당: 준구
#   POST /report
#
# 정해진 규칙 (정책 OPS-01, ERR-001)
#   - 로그인 없음. 누구나 신고 가능, 수정 권한은 없음
#   - 신고 종류: 상호 연결 오류 / 위반 기록 오류 / 인증 정보 오류
#   - DB 에 reports 표를 만들어 저장 (관리번호, 종류, 내용, 신고시각)
#       서버 켤 때 없으면 만들기: CREATE TABLE IF NOT EXISTS reports(...)  → db.execute 사용
#   - 신고자 이름·연락처 같은 개인정보는 받지 않음
#   - 값은 꼭 ? 로 넘기기
# ─────────────────────────────────────────────────────────────
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from db import execute

router = APIRouter(tags=['오류 신고 (준구)'])


class Report(BaseModel):
    """프론트가 보내는 신고 내용 (JSON)"""
    store_id: str          # 관리번호
    kind: str              # '상호 연결' / '위반 기록' / '인증 정보'
    content: str           # 신고 내용


@router.post('/report')
def report(r: Report):
    """응답 예: {'접수': True}"""
    raise HTTPException(501, '아직 구현 전 (담당: 준구)')

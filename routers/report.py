# ─────────────────────────────────────────────────────────────
# 오류 신고 API — 담당: 준구  (노션 REPORT-001)
#   POST /report
#
# 정해진 규칙 (정책 OPS-01, ERR-001)
#   - 로그인 없음. 누구나 신고 가능, 수정 권한은 없음
#   - 신고 종류: 상호 연결 오류 / 위반 기록 오류 / 인증 정보 오류
#   - DB 의 reports 표에 저장 (관리번호, 종류, 내용, 신고시각, 상태)
#     → 병윤이 export_sql.py 로 공유 DB(sql.gz)에 같이 내보냄 (팀 전체가 같은 신고 목록을 봄)
#   - 서비스 14개 구가 아닌 가게·없는 가게는 404 (가게 상세 API 와 같음)
#   - 접수된 신고는 '검토 중' 상태로 저장 → 팀이 확인 후 수정
#   - 신고자 이름·연락처 같은 개인정보는 받지 않음
#   - 값은 꼭 ? 로 넘기기
#   - 요청·응답 키는 영어 camelCase (가게 상세 API 와 같은 형식), 값은 한글 그대로
# ─────────────────────────────────────────────────────────────
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from db import execute, query

router = APIRouter(tags=['오류 신고 (준구)'])

KINDS = ('상호 연결', '위반 기록', '인증 정보')
CONTENT_MAX = 1000
KST = timezone(timedelta(hours=9))

# 표가 없으면 만든다. api.py 는 병윤만 고치므로 서버 시작 코드에 넣지 않고,
# 신고가 들어올 때마다 실행한다 (IF NOT EXISTS 라서 이미 있으면 아무 일도 안 함).
CREATE_REPORTS = '''
    CREATE TABLE IF NOT EXISTS reports (
        번호      INTEGER PRIMARY KEY AUTOINCREMENT,
        관리번호  TEXT NOT NULL,
        종류      TEXT NOT NULL,
        내용      TEXT NOT NULL,
        신고시각  TEXT NOT NULL,
        상태      TEXT NOT NULL DEFAULT '검토 중'
    )'''


class Report(BaseModel):
    """프론트가 보내는 신고 내용 (JSON)"""
    storeId: str           # 관리번호 (다른 API 응답의 storeId 와 같은 이름)
    kind: str              # '상호 연결' / '위반 기록' / '인증 정보'
    content: str           # 신고 내용


@router.post('/report')
def report(r: Report):
    """요청 예: {'storeId': '3240000-101-2019-00012', 'kind': '위반 기록', 'content': '...'}
    응답 예: {'received': True}"""
    store_id = r.storeId.strip()
    content = r.content.strip()

    # 1) 입력값 확인
    if r.kind not in KINDS:
        raise HTTPException(400, f"신고 종류는 {', '.join(KINDS)} 중 하나여야 합니다.")
    if not content:
        raise HTTPException(400, '신고 내용을 입력해 주세요.')
    if len(content) > CONTENT_MAX:
        raise HTTPException(400, f'신고 내용은 {CONTENT_MAX}자 이하로 입력해 주세요.')

    # 2) 신고 대상 상호가 서비스 14개 구(coverage)에 있는지 확인 (store.py 와 같은 기준·문구)
    if not query('SELECT 1 FROM stores s JOIN coverage c ON c.구 = s.구 WHERE s.관리번호 = ?', (store_id,)):
        raise HTTPException(404, '해당 상호가 없습니다.')

    # 3) 저장 ('검토 중' 상태로)
    execute(CREATE_REPORTS)
    execute(
        'INSERT INTO reports (관리번호, 종류, 내용, 신고시각) VALUES (?, ?, ?, ?)',
        (store_id, r.kind, content, datetime.now(KST).isoformat(timespec='seconds')),
    )
    return {'received': True}

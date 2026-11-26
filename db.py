# ─────────────────────────────────────────────────────────────
# DB 공용 도구 (모든 API 파일이 같이 씀) — 담당: 병윤
#   DB 위치는 여기서만 정한다. 각자 파일에 경로를 따로 적지 말 것.
# ─────────────────────────────────────────────────────────────
import sqlite3
from pathlib import Path

DB = Path(__file__).parent / 'data' / 'hygiene.db'
START = '2024-01-01'          # 처분일 이 날짜 이후 기록만 보여줌 (팀 결정)


def query(sql, params=()):
    """SQL을 실행하고 결과를 [{열이름: 값}, ...] 로 돌려준다.
    ⚠️ 값은 꼭 ? 자리로 넘길 것: query('... WHERE 구 = ?', (gu,))
       문자열을 직접 붙이면(f'... {gu}') SQL 인젝션(해킹) 위험"""
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    rows = con.execute(sql, params).fetchall()
    con.close()
    return [dict(r) for r in rows]


def execute(sql, params=()):
    """INSERT·UPDATE·CREATE 처럼 DB를 바꾸는 SQL 실행 (신고 저장 등)"""
    con = sqlite3.connect(DB)
    con.execute(sql, params)
    con.commit()
    con.close()


def has_table(name):
    """표가 있는지 (scores 처럼 나중에 생기는 표 확인용)"""
    return bool(query("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)))


def service_gu():
    """서비스 14개 구 목록 (DB의 coverage 표 기준)"""
    return [r['구'] for r in query('SELECT 구 FROM coverage')]

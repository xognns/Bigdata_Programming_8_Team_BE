"""공유 DB 불러오기(build/load_sql.py) 테스트 — 오류 신고(reports)가 사라지지 않는지"""
import gzip
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'build'))
import load_sql  # noqa: E402

SHARED = ('test-1', '위반 기록', '공유본에 있는 신고', '2026-11-28T10:00:00+09:00', '검토 중')
LOCAL = ('test-1', '상호 연결', '내 컴퓨터에만 있는 신고', '2026-11-28T11:00:00+09:00', '검토 중')


def make_sql_gz(path):
    """stores 1곳 + 공유 신고 1건이 든 sql.gz (export_sql.py 가 만드는 것과 같은 형식)"""
    mem = sqlite3.connect(':memory:')
    mem.execute('CREATE TABLE stores (관리번호 TEXT)')
    mem.execute("INSERT INTO stores VALUES ('test-1')")
    mem.execute(load_sql.CREATE_REPORTS)
    mem.execute(f'INSERT INTO reports ({load_sql.REPORT_COLS}) VALUES (?, ?, ?, ?, ?)', SHARED)
    mem.commit()
    with gzip.open(path, 'wt', encoding='utf-8') as f:
        for line in mem.iterdump():
            f.write(line + '\n')


def reports(db):
    con = sqlite3.connect(db)
    rows = con.execute(f'SELECT {load_sql.REPORT_COLS} FROM reports ORDER BY 신고시각').fetchall()
    con.close()
    return rows


def test_fresh_load_has_shared_reports(tmp_path):
    src, db = tmp_path / 'h.sql.gz', tmp_path / 'data' / 'h.db'
    make_sql_gz(src)

    assert load_sql.load(src, db) == 0
    assert reports(db) == [SHARED]


def test_local_only_reports_are_kept_and_duplicates_are_not(tmp_path):
    src, db = tmp_path / 'h.sql.gz', tmp_path / 'h.db'
    make_sql_gz(src)
    con = sqlite3.connect(db)                      # 불러오기 전 내 DB: 공유본과 같은 신고 + 나만 있는 신고
    con.execute(load_sql.CREATE_REPORTS)
    con.executemany(f'INSERT INTO reports ({load_sql.REPORT_COLS}) VALUES (?, ?, ?, ?, ?)', [SHARED, LOCAL])
    con.commit(); con.close()

    assert load_sql.load(src, db) == 1
    assert reports(db) == [SHARED, LOCAL]


def test_old_db_without_reports_table(tmp_path):
    src, db = tmp_path / 'h.sql.gz', tmp_path / 'h.db'
    make_sql_gz(src)
    sqlite3.connect(db).close()                    # reports 표가 없는 예전 DB

    assert load_sql.load(src, db) == 0
    assert reports(db) == [SHARED]

# ─────────────────────────────────────────────────────────────
# SQL 파일 → DB (팀원 모두 사용)
#   sql/hygiene.sql.gz  →  data/hygiene.db
#
#   실행 (레포 맨 위 폴더에서):  python build/load_sql.py
#   git pull 로 sql/hygiene.sql.gz 가 바뀌었으면 다시 실행
#
#   sqlite3 프로그램 없이 파이썬만으로 동작 (윈도우·맥 똑같음)
#   기존 data/hygiene.db 는 지우고 새로 만든다.
#   단, 내 컴퓨터에만 있던 오류 신고(reports)는 지우지 않고 새 DB 에 다시 넣는다
#   (공유 파일에 이미 있는 신고와 같으면 한 번만 남김)
# ─────────────────────────────────────────────────────────────
import gzip
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'sql' / 'hygiene.sql.gz'
DB = ROOT / 'data' / 'hygiene.db'

# 신고 한 건을 구별하는 칸 (번호는 컴퓨터마다 다르게 붙으므로 비교에 안 씀)
REPORT_COLS = '관리번호, 종류, 내용, 신고시각, 상태'
CREATE_REPORTS = '''
    CREATE TABLE IF NOT EXISTS reports (
        번호      INTEGER PRIMARY KEY AUTOINCREMENT,
        관리번호  TEXT NOT NULL,
        종류      TEXT NOT NULL,
        내용      TEXT NOT NULL,
        신고시각  TEXT NOT NULL,
        상태      TEXT NOT NULL DEFAULT '검토 중'
    )'''                                   # routers/report.py 의 CREATE_REPORTS 와 같은 모양


def local_reports(path):
    """지우기 전 DB 에 있던 신고 목록. DB 나 reports 표가 없으면 빈 목록"""
    if not path.exists():
        return []
    con = sqlite3.connect(path)
    try:
        return con.execute(f'SELECT {REPORT_COLS} FROM reports').fetchall()
    except sqlite3.OperationalError:       # reports 표가 아직 없음
        return []
    finally:
        con.close()


def load(src, db):
    """src(sql.gz)로 db 를 새로 만들고, 원래 db 에만 있던 신고를 다시 넣는다. 다시 넣은 신고 수를 돌려준다."""
    kept = local_reports(db)
    db.parent.mkdir(exist_ok=True)
    db.unlink(missing_ok=True)

    # isolation_level=None : SQL 파일 안의 BEGIN / COMMIT 을 그대로 따름
    con = sqlite3.connect(db, isolation_level=None)

    # 한 줄씩 읽다가 문장 하나가 완성되면(; 로 끝나면) 실행 → 메모리 적게 씀
    buf = ''
    with gzip.open(src, 'rt', encoding='utf-8') as f:
        for line in f:
            buf += line
            if sqlite3.complete_statement(buf):
                con.execute(buf)
                buf = ''

    # 내 컴퓨터에만 있던 신고 되살리기
    con.execute(CREATE_REPORTS)
    shared = set(con.execute(f'SELECT {REPORT_COLS} FROM reports'))
    new = [r for r in kept if r not in shared]
    con.executemany(f'INSERT INTO reports ({REPORT_COLS}) VALUES (?, ?, ?, ?, ?)', new)
    con.close()
    return len(new)


if __name__ == '__main__':
    restored = load(SRC, DB)
    print(f'{DB.relative_to(ROOT)}  {DB.stat().st_size / 1e6:.1f} MB 만들기 완료')
    if restored:
        print(f'내 컴퓨터에만 있던 신고 {restored}건을 다시 넣었습니다')

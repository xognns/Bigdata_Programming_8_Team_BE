# ─────────────────────────────────────────────────────────────
# SQL 파일 → DB (팀원 모두 사용)
#   sql/hygiene.sql.gz  →  data/hygiene.db
#
#   실행 (레포 맨 위 폴더에서):  python build/load_sql.py
#   git pull 로 sql/hygiene.sql.gz 가 바뀌었으면 다시 실행
#
#   sqlite3 프로그램 없이 파이썬만으로 동작 (윈도우·맥 똑같음)
#   ⚠️ 기존 data/hygiene.db 는 지우고 새로 만듦 (내가 쌓은 reports 신고도 사라짐)
# ─────────────────────────────────────────────────────────────
import gzip
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'sql' / 'hygiene.sql.gz'
DB = ROOT / 'data' / 'hygiene.db'

DB.parent.mkdir(exist_ok=True)
DB.unlink(missing_ok=True)

# isolation_level=None : SQL 파일 안의 BEGIN / COMMIT 을 그대로 따름
con = sqlite3.connect(DB, isolation_level=None)

# 한 줄씩 읽다가 문장 하나가 완성되면(; 로 끝나면) 실행 → 메모리 적게 씀
buf = ''
with gzip.open(SRC, 'rt', encoding='utf-8') as f:
    for line in f:
        buf += line
        if sqlite3.complete_statement(buf):
            con.execute(buf)
            buf = ''
con.close()

print(f'{DB.relative_to(ROOT)}  {DB.stat().st_size / 1e6:.1f} MB 만들기 완료')

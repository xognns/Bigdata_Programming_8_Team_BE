# ─────────────────────────────────────────────────────────────
# ⑥ DB → SQL 파일 (깃허브 공유용) — 담당: 병윤
#   data/hygiene.db  →  sql/hygiene.sql.gz
#
#   실행 (레포 맨 위 폴더에서):  python build/export_sql.py
#
#   왜 .gz 로 압축하나?
#     SQL 그대로는 약 210MB → 깃허브는 100MB 넘는 파일을 거부함
#     gzip 으로 압축하면 약 45MB (내용은 똑같은 SQL)
#
#   공유 파일에서 빼는 것
#     - violations.원문 : 위반내용 원문 (개인정보가 섞일 수 있음, 분류는 이미 끝남)
#   공유 파일에 넣는 것 (11-28 팀 결정)
#     - reports 표      : 오류 신고. 시연·운영 서버(병윤 맥)에 쌓인 신고를 팀 전체가 같이 봄
#                         (신고는 이름·연락처를 안 받음. 레포는 private 유지)
#
#   ⚠️ 이 파일(sql/hygiene.sql.gz)은 병윤만 커밋 (여러 명이 고치면 충돌남)
#      좋은 기록·샵인샵·점수 스크립트가 바뀌면 병윤이 다시 돌리고 이 파일을 갱신
# ─────────────────────────────────────────────────────────────
import gzip
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'data' / 'hygiene.db'
OUT = ROOT / 'sql' / 'hygiene.sql.gz'

# 1) 원본 DB 를 메모리로 복사 (원본은 건드리지 않음)
src = sqlite3.connect(SRC)
mem = sqlite3.connect(':memory:')
src.backup(mem)
src.close()

# 2) 공유하면 안 되는 것 지우기
mem.execute('UPDATE violations SET 원문 = NULL')
mem.commit()

# 3) SQL 문장으로 내보내서 gzip 압축 (mtime=0 → 내용이 같으면 파일도 똑같이 나옴)
OUT.parent.mkdir(exist_ok=True)
with open(OUT, 'wb') as raw, gzip.GzipFile(fileobj=raw, mode='wb', mtime=0) as gz:
    for line in mem.iterdump():
        gz.write((line + '\n').encode('utf-8'))

print(f'{OUT.relative_to(ROOT)}  {OUT.stat().st_size / 1e6:.1f} MB')

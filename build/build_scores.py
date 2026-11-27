# ─────────────────────────────────────────────────────────────
# ⑤ 가게별 점수·백분위 → hygiene.db 의 scores 표 — 담당: 준혁
#
# 사용 (data 폴더에서):  python ../build/build_scores.py
#        (레포 맨 위에서):  python build/build_scores.py      ← data/hygiene.db 를 씀
#   - scores 표를 "새로" 만든다 (실행할 때마다 처음부터)
#   - 가중치: build/grade.py 의 WEIGHTS (설문 평균을 민맥스 1~10 으로 스케일링한 값)
#
# 규칙 (정책정의서 POL-SCR-01, 계산은 grade.py)
#   - 대상 기록: 위생 관련(위생 = 1) + 가게에 연결됨 + 처분일 2024-01-01 이후 (db.START)
#   - 대상 가게: 서비스 14개 구(coverage)의 영업 중인 가게 중 점수 대상 위반이 1건 이상
#   - 점수   : 14개 구 모두 계산
#   - 백분위 : 자료범위가 '전체'인 구의 가게끼리만 계산. 나머지 구는 NULL
#              (영업정지 이상만 받은 구는 가벼운 위반이 빠져 점수가 낮게 나오므로 섞지 않음)
#   - 계산 완료 대상은 score_evaluated에 저장한다. 점수 없는 대상은 자료 범위에 따라 표시한다.
# ─────────────────────────────────────────────────────────────
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))                 # db.py (START, DB 경로) 를 불러오기 위해

import db                                                            # noqa: E402
from grade import FULL, WEIGHTS, missing_weights, percentiles, store_score  # noqa: E402

OPEN = '영업/정상'                             # stores.영업상태 값 (행안부 인허가 자료 표기)


def build(con, weights=None, start=db.START):
    """con(열려 있는 DB 연결)에 scores 표를 새로 만들고, 넣은 줄 [(관리번호, 점수, 백분위), ...] 을 돌려준다."""
    weights = WEIGHTS if weights is None else weights
    빈칸 = missing_weights(weights)
    if 빈칸:
        raise ValueError('grade.py 의 WEIGHTS 에 설문 평균을 먼저 넣어야 합니다. 비어 있는 소분류: '
                         + ', '.join(빈칸))

    # 1) 가게별 위반 기록 모으기 (구·자료범위는 가게 명부 기준)
    records = defaultdict(list)                # 관리번호 → [(소분류, 처분일), ...]
    full = set()                               # 자료범위가 '전체'인 구의 가게
    for 관리번호, 소분류, 처분일, 자료범위 in con.execute('''
            SELECT v.관리번호, v.소분류, v.처분일, c.자료범위
            FROM violations v
            JOIN stores s ON s.관리번호 = v.관리번호
            JOIN coverage c ON c.구 = s.구
            WHERE v.위생 = 1 AND v.처분일 >= ? AND s.영업상태 = ?''', (start, OPEN)):
        records[관리번호].append((소분류, 처분일))
        if 자료범위 == FULL:
            full.add(관리번호)

    # 2) 점수 (점수 대상 위반이 없는 가게는 None → 표에 넣지 않음)
    scores = {}
    for 관리번호, recs in records.items():
        점수 = store_score(recs, weights)
        if 점수 is not None:
            scores[관리번호] = 점수

    # 3) 백분위: '전체' 구 가게끼리만
    rank = percentiles({k: v for k, v in scores.items() if k in full})

    rows = [(k, v, rank.get(k)) for k, v in sorted(scores.items())]
    # 계산 대상 전체를 함께 저장해 계산하지 않은 가게와 점수 대상 기록이 없는 가게를 구분한다.
    # 두 표는 같은 트랜잭션으로 교체하므로 실패 시 이전 결과가 유지된다.
    con.execute('SAVEPOINT score_rebuild')
    try:
        con.execute('DROP TABLE IF EXISTS scores')
        con.execute('''CREATE TABLE scores(
          관리번호 TEXT PRIMARY KEY,   -- 가게
          점수 REAL,                   -- 높을수록 좋지 않은 방향
          백분위 REAL)''')             # '전체' 구 외에는 NULL
        con.executemany('INSERT INTO scores VALUES (?,?,?)', rows)
        con.execute('DROP TABLE IF EXISTS score_evaluated')
        con.execute('CREATE TABLE score_evaluated(관리번호 TEXT PRIMARY KEY)')
        con.execute('''INSERT INTO score_evaluated SELECT s.관리번호 FROM stores s
                       JOIN coverage c ON c.구 = s.구 WHERE s.영업상태 = ?''', (OPEN,))
        con.execute('RELEASE SAVEPOINT score_rebuild')
    except Exception:
        con.execute('ROLLBACK TO SAVEPOINT score_rebuild')
        con.execute('RELEASE SAVEPOINT score_rebuild')
        raise
    return rows


if __name__ == '__main__':
    path = Path('hygiene.db') if Path('hygiene.db').exists() else db.DB
    if not path.exists():
        sys.exit(f'{path} 가 없습니다. 먼저 python build/load_sql.py 를 실행하세요.')
    con = sqlite3.connect(path)
    try:
        rows = build(con)
    except ValueError as e:
        sys.exit(str(e))
    finally:
        con.close()
    with_rank = [r for r in rows if r[2] is not None]
    print(f'scores {len(rows)}곳 (백분위 있음 {len(with_rank)}곳, 없음 {len(rows) - len(with_rank)}곳)')
    if rows:
        print(f'점수 범위 {min(r[1] for r in rows)} ~ {max(r[1] for r in rows)}')

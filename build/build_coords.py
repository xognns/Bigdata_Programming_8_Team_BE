# ─────────────────────────────────────────────────────────────
# ②-1 가게 좌표 → 위도·경도 (stores.lat, stores.lng) — 담당: 병윤
#
# 사용 (data 폴더에서):  python ../build/build_coords.py      (build_db.py 다음에 실행)
#
#   - 행안부 인허가 자료의 좌표(stores.x, y)는 지도에서 바로 못 쓰는 평면 좌표다
#     (EPSG:5174, 중부원점 Bessel). 이걸 지도용 위도·경도(EPSG:4326)로 바꿔 저장한다.
#   - 외부 주소 변환 서비스를 부르지 않는다 → API 키·호출 한도·재시도가 필요 없음
#   - 좌표가 없거나 변환 결과가 서울 밖이면 lat·lng 를 NULL 로 둔다
#     → 프론트가 지도에 안 찍고 "좌표 정보를 확인할 수 없습니다." 를 보여 줌
#   - 좌표계 확인 (11-28): 구청·역 주변 가게 6곳을 위치를 아는 곳과 비교 → 5174 는 6~50m 차이,
#     2097·5181 은 250~340m 어긋남
# ─────────────────────────────────────────────────────────────
import sqlite3
from pathlib import Path

from pyproj import Transformer

SOURCE = 'EPSG:5174'                      # 행안부 LOCALDATA 좌표정보(X, Y)
TARGET = 'EPSG:4326'                      # 위도·경도 (네이버 지도 등)
SEOUL = (37.40, 37.72, 126.75, 127.20)    # 서울 범위 (위도 최소·최대, 경도 최소·최대). 밖이면 잘못된 좌표로 보고 버림


def to_latlng(x, y, transformer):
    """평면 좌표 → (위도, 경도). 없거나 서울 밖이면 (None, None)"""
    if x is None or y is None:
        return None, None
    lng, lat = transformer.transform(x, y)              # always_xy=True 라서 (경도, 위도) 순서로 나옴
    if not (SEOUL[0] <= lat <= SEOUL[1] and SEOUL[2] <= lng <= SEOUL[3]):
        return None, None
    return round(lat, 6), round(lng, 6)                 # 소수 6자리 ≈ 10cm


def build(con):
    """stores 표에 lat·lng 칸을 (없으면) 만들고 채운다. (전체 가게 수, 좌표 넣은 수) 를 돌려준다."""
    cols = {r[1] for r in con.execute('PRAGMA table_info(stores)')}
    for col in ('lat', 'lng'):
        if col not in cols:
            con.execute(f'ALTER TABLE stores ADD COLUMN {col} REAL')
    transformer = Transformer.from_crs(SOURCE, TARGET, always_xy=True)
    rows = [(*to_latlng(x, y, transformer), 관리번호)
            for 관리번호, x, y in con.execute('SELECT 관리번호, x, y FROM stores')]
    con.executemany('UPDATE stores SET lat = ?, lng = ? WHERE 관리번호 = ?', rows)
    con.commit()
    return len(rows), sum(r[0] is not None for r in rows)


if __name__ == '__main__':
    con = sqlite3.connect(Path('hygiene.db'))
    total, done = build(con)
    open_total, open_done = con.execute('''
        SELECT COUNT(*), COUNT(s.lat) FROM stores s JOIN coverage c ON c.구 = s.구
        WHERE s.영업상태 = '영업/정상' ''').fetchone()
    con.close()
    print(f'전체 가게 {total}곳 중 좌표 {done}곳')
    print(f'서비스 14개 구 영업 중 {open_total}곳 중 좌표 {open_done}곳 (없음 {open_total - open_done}곳)')

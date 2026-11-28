"""좌표 변환(build/build_coords.py) 테스트 — 행안부 평면 좌표 → 위도·경도"""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'build'))
import build_coords  # noqa: E402


@pytest.fixture
def con():
    con = sqlite3.connect(':memory:')
    con.executescript('''
        CREATE TABLE stores (관리번호 TEXT, x REAL, y REAL);
        INSERT INTO stores VALUES
            ('gangdong', 210863.0, 447546.0),    -- 강동구청 (성내로 25) 안 가게의 실제 행안부 좌표
            ('no-xy',    NULL,     NULL),        -- 좌표 없음
            ('outside',  100.0,    100.0);       -- 서울 밖으로 변환되는 잘못된 좌표
    ''')
    yield con
    con.close()


def latlng(con, store_id):
    return con.execute('SELECT lat, lng FROM stores WHERE 관리번호 = ?', (store_id,)).fetchone()


def test_converts_to_seoul_latitude_longitude(con):
    total, done = build_coords.build(con)

    assert (total, done) == (3, 1)
    lat, lng = latlng(con, 'gangdong')
    # 강동구청(37.5301, 127.1238) 에서 100m 안쪽 (위도·경도 0.001 ≈ 100m)
    assert abs(lat - 37.5301) < 0.001 and abs(lng - 127.1238) < 0.001


def test_missing_or_outside_coordinates_become_null(con):
    build_coords.build(con)

    assert latlng(con, 'no-xy') == (None, None)
    assert latlng(con, 'outside') == (None, None)


def test_can_run_twice(con):
    # build_db.py 다음에 다시 실행해도 칸을 또 만들다 에러 나지 않음
    build_coords.build(con)
    assert build_coords.build(con) == (3, 1)

import sqlite3
import sys
from pathlib import Path

from fastapi.testclient import TestClient

import db
from api import app

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'build'))
import build_scores  # noqa: E402


def test_search_and_detail_distinguish_calculation_states(tmp_path, monkeypatch):
    path = tmp_path / 'scores.sqlite'
    with sqlite3.connect(path) as con:
        con.executescript('''
            CREATE TABLE stores (관리번호 TEXT, 사업장명 TEXT, 업태 TEXT, 구 TEXT,
                도로명주소 TEXT, 지번주소 TEXT, 영업상태 TEXT);
            CREATE TABLE coverage (구 TEXT, 자료범위 TEXT, 설명 TEXT);
            CREATE TABLE violations (관리번호 TEXT, 소분류 TEXT, 처분일 TEXT,
                위생 INTEGER, 처분 TEXT, 출처 TEXT);
            CREATE TABLE good_records (관리번호 TEXT, 종류 TEXT, 등급 TEXT, 지정일 TEXT, 만료일 TEXT);
            INSERT INTO coverage VALUES ('전체구', '전체', ''), ('부분구', '과태료 미제공', '');
            INSERT INTO stores VALUES
                ('scored', '가게 점수', '', '전체구', '', '', '영업/정상'),
                ('excluded', '가게 제외', '', '전체구', '', '', '영업/정상'),
                ('partial', '가게 부분', '', '부분구', '', '', '영업/정상');
            INSERT INTO violations VALUES
                ('scored', '폐기물 용기', '2025-01-01', 1, '과태료', '테스트'),
                ('excluded', '위생교육 미이수', '2025-01-01', 1, '과태료', '테스트');
            ALTER TABLE stores ADD COLUMN lat REAL;   -- 지도 좌표 칸 (build_coords.py)
            ALTER TABLE stores ADD COLUMN lng REAL;
        ''')
    monkeypatch.setattr(db, 'DB', path)
    with TestClient(app) as client:
        assert client.get('/store/excluded').json()['scoreStatus'] == 'DATA_NOT_READY'
        with sqlite3.connect(path) as con:
            build_scores.build(con)
            con.execute("INSERT INTO stores VALUES ('new', '가게 신규', '', '전체구', '', '', '영업/정상', NULL, NULL)")

        for store_id, expected in [('scored', 'AVAILABLE'), ('excluded', 'NO_SCORABLE_RECORD'),
                                   ('partial', 'INSUFFICIENT_COVERAGE'), ('new', 'DATA_NOT_READY')]:
            detail = client.get(f'/store/{store_id}').json()
            assert detail['scoreStatus'] == expected
            results = client.get('/search', params={
                'gu': '부분구' if store_id == 'partial' else '전체구', 'q': '가게'
            }).json()
            assert next(s for s in results if s['storeId'] == store_id)['scoreStatus'] == expected
        assert client.get('/store/excluded').json()['violations'][0]['reason'] == '위생교육 미이수'
        assert client.get('/store/scored').json()['score']['score'] is not None

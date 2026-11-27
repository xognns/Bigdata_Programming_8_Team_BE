import csv
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'build'))

import load_good  # noqa: E402


# ── 다듬는 함수 ──
@pytest.mark.parametrize('raw, expected', [
    ('2024.3.5', '2024-03-05'),
    ('20240305', '2024-03-05'),
    ('2024-03-05', '2024-03-05'),
    ('2024-03-05 00:00:00', '2024-03-05'),
    ('', None),
    (None, None),
])
def test_clean_date(raw, expected):
    assert load_good.clean_date(raw) == expected


def test_road_key_drops_city_floor_and_brackets():
    assert load_good.road_key('서울특별시 용산구 후암로 95-1, 2층 (후암동)') == '용산구 후암로 95-1'


def test_jibun_key():
    assert load_good.jibun_key('서울특별시 용산구 동자동 11-3 1층') == '용산구 동자동 11-3'
    assert load_good.jibun_key('서울특별시 용산구 후암로 95-1') is None


@pytest.mark.parametrize('kind, start, end, expected', [
    ('위생등급', '2024-03-05', None, '2026-03-05'),      # 위생등급 유효기간 2년
    ('위생등급', '2024-02-29', None, '2026-02-28'),      # 2026년에는 2월 29일이 없음
    ('위생등급', '2024-03-05', '2025-01-01', '2025-01-01'),
    ('위생등급', None, None, None),
    ('모범음식점', '2024-03-05', None, None),            # 만료일 없는 좋은 기록은 계속 유효 (POL-INF-02)
])
def test_expiry(kind, start, end, expected):
    assert load_good.expiry(kind, start, end) == expected


def test_standardize_maps_agency_column_names_and_drops_owner():
    row = {'업소명': ' 김밥천국 ', '소재지': '서울특별시 용산구 후암로 95-1', '지정등급': '매우우수',
           '지정일자': '20240305', '대표자': '홍길동'}

    assert load_good.standardize(row, 'good/위생등급.xlsx') == {
        '상호': '김밥천국', '주소': '서울특별시 용산구 후암로 95-1', '등급': '매우우수',
        '지정일': '20240305', '만료일': '', '종류': '위생등급',
    }
    assert load_good.standardize(row, 'good/모범음식점.xlsx')['종류'] == '모범음식점'


# ── 임시 DB에 연결 ──
@pytest.fixture
def con(tmp_path):
    with closing(sqlite3.connect(tmp_path / 'test.sqlite')) as connection:
        connection.executescript('''
            CREATE TABLE stores (
                관리번호 TEXT, 사업장명 TEXT, 도로명주소 TEXT, 지번주소 TEXT, 영업상태 TEXT);
            INSERT INTO stores VALUES
                ('closed', '김밥천국', '서울특별시 용산구 후암로 95-1 (후암동)', '서울특별시 용산구 후암동 1-1', '폐업'),
                ('open', '김밥 천국', '서울특별시 용산구 후암로 95-1, 1층', '서울특별시 용산구 후암동 1-1', '영업/정상'),
                ('other', '다른식당', '서울특별시 용산구 후암로 95-1, 2층', '서울특별시 용산구 후암동 1-1', '영업/정상'),
                ('jibun', '지번식당', NULL, '서울특별시 용산구 동자동 11-3', '영업/정상'),
                ('branch', '맛있는국밥 후암점', '서울특별시 용산구 후암로 200', '', '영업/정상');
        ''')
        yield connection


def test_match_prefers_open_store_with_same_name(con):
    index = load_good.build_index(con)

    assert load_good.match(index, '서울특별시 용산구 후암로 95-1', '김밥천국') == 'open'


def test_match_never_links_by_address_alone(con):
    index = load_good.build_index(con)

    assert load_good.match(index, '서울특별시 용산구 후암로 95-1', '전혀다른가게') is None
    assert load_good.match(index, '서울특별시 용산구 없는로 1', '김밥천국') is None


def test_match_uses_jibun_address_and_partial_name(con):
    index = load_good.build_index(con)

    assert load_good.match(index, '서울특별시 용산구 동자동 11-3', '지번식당') == 'jibun'
    assert load_good.match(index, '서울특별시 용산구 후암로 200', '맛있는국밥') == 'branch'


def test_load_builds_good_records_from_csv(con, tmp_path):
    path = tmp_path / '위생등급.csv'
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['업소명', '소재지', '지정등급', '지정일자', '대표자'])
        writer.writerow(['김밥천국', '서울특별시 용산구 후암로 95-1', '매우우수', '2024.3.5', '홍길동'])
        writer.writerow(['없는가게', '서울특별시 용산구 후암로 95-1', '우수', '2024.3.5', '홍길동'])
        writer.writerow(['부산가게', '부산광역시 중구 중앙대로 1', '우수', '2024.3.5', '홍길동'])

    unmatched = load_good.load(con, [str(path)])

    rows = con.execute('SELECT 관리번호, 종류, 등급, 지정일, 만료일, 원본상호, 출처 FROM good_records').fetchall()
    assert rows == [
        ('open', '위생등급', '매우우수', '2024-03-05', '2026-03-05', '김밥천국', '위생등급.csv'),
        (None, '위생등급', '우수', '2024-03-05', '2026-03-05', '없는가게', '위생등급.csv'),   # 서울 밖은 빠짐
    ]
    assert [r['상호'] for r in unmatched] == ['없는가게']
    # 대표자 이름은 DB에도, 미연결 목록에도 남지 않는다 (POL-DAT-02)
    assert '홍길동' not in str(con.execute('SELECT * FROM good_records').fetchall())
    assert '홍길동' not in str(unmatched)


def test_load_starts_from_scratch_each_time(con, tmp_path):
    path = tmp_path / '모범음식점.csv'
    path.write_text('상호,주소,지정일\n지번식당,서울특별시 용산구 동자동 11-3,2023-05-01\n', encoding='utf-8-sig')

    load_good.load(con, [str(path)])
    load_good.load(con, [str(path)])

    assert con.execute('SELECT 관리번호, 종류, 등급, 만료일 FROM good_records').fetchall() == [
        ('jibun', '모범음식점', None, None),
    ]

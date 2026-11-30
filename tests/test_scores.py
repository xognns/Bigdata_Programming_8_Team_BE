import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'build'))

import build_scores  # noqa: E402
import grade  # noqa: E402

# 노션 「위생 등급 총정리」 계산 예시의 설명용 가정값 (실제 설문 결과 아님)
W = {
    '이물: 금속·유리 등': 8.5,
    '이물: 비닐·플라스틱·머리카락·벌레 등': 6.0,
    '조리장 위생불량·불결': 5.0,
    '건강진단 미실시': 4.5,
    '위생모·마스크·위생복': 3.5,
    '폐기물 용기': 3.0,
}


# ── grade.py: 점수 ──
@pytest.mark.parametrize('records, score', [
    ([('폐기물 용기', '2025-04-01')], 3.0),
    ([('이물: 비닐·플라스틱·머리카락·벌레 등', '2025-04-01')], 6.0),
    ([('이물: 금속·유리 등', '2025-04-01')], 8.5),
    ([('조리장 위생불량·불결', '2025-04-01'), ('조리장 위생불량·불결', '2025-09-01')], 10.0),
    ([('폐기물 용기', '2025-04-01'), ('위생모·마스크·위생복', '2025-04-01'),
      ('건강진단 미실시', '2025-04-01')], 11.0),
])
def test_score_matches_notion_examples(records, score):
    assert grade.store_score(records, W) == score


def test_repeat_is_doubled_once_even_for_three_or_more():
    records = [('폐기물 용기', d) for d in ('2024-05-01', '2025-05-01', '2026-05-01')]

    assert grade.store_score(records, W) == 6.0


def test_same_day_duplicates_are_not_a_repeat():
    # 같은 처분이 두 출처에 겹쳐 들어와도 같은 날이면 1회
    records = [('폐기물 용기', '2025-04-01'), ('폐기물 용기', '2025-04-01')]

    assert grade.store_score(records, W) == 3.0


def test_repeat_applies_per_category():
    records = [('폐기물 용기', '2025-04-01'), ('폐기물 용기', '2025-08-01'),
               ('건강진단 미실시', '2025-04-01')]

    assert grade.store_score(records, W) == 3.0 * 2 + 4.5


def test_excluded_categories_do_not_count():
    records = [('위생교육 미이수', '2025-01-01'), ('위생교육 미이수', '2026-01-01'),
               ('시설기준 위반(내용 불명)', '2025-01-01')]

    assert grade.store_score(records, W) is None
    assert grade.store_score(records + [('폐기물 용기', '2025-04-01')], W) == 3.0


def test_no_records_means_no_score():
    assert grade.store_score([], W) is None


def test_unknown_category_raises():
    with pytest.raises(ValueError, match='새 분류'):
        grade.store_score([('새 분류', '2025-01-01')], W)


def test_empty_weight_raises():
    with pytest.raises(ValueError, match='폐기물 용기'):
        grade.store_score([('폐기물 용기', '2025-01-01')], {'폐기물 용기': None})


@pytest.mark.parametrize('coverage, expected', [
    ('전체', '점수 대상 기록 없음'),
    ('과태료 미제공', '판단 불가'),               # POL-SCR-02: 가벼운 위반 자료가 없는 구
    ('영업정지 이상만', '판단 불가'),
    (None, '판단 불가'),                          # 자료범위를 모르는 구
])
def test_no_score_reason_separates_no_record_from_unknown(coverage, expected):
    assert grade.no_score_reason(coverage) == expected


def test_weights_are_minmax_scaled_to_1_10():
    # 기준 점수(1~5점)를 민맥스 1~10 으로 바꾼 값: 가장 덜 꺼리는 위반 1점, 선행연구 3개(5점) 10점
    assert not grade.missing_weights()
    assert min(grade.WEIGHTS.values()) == 1.0
    assert max(grade.WEIGHTS.values()) == 10.0
    assert grade.WEIGHTS['위생모·마스크·위생복'] == 1.0
    assert {k for k, w in grade.WEIGHTS.items() if w == 10.0} == grade.PAPER == {
        '부패·변질·보관 온도', '음식 재사용', '이물: 금속·유리 등'}
    assert grade.WEIGHTS['해충·설치류'] == 8.53                 # 설문 최고(4.675)지만 5점보다 낮음


def test_weights_match_survey_and_paper_base_scores():
    # WEIGHTS 숫자를 손으로 적었으므로, 설문 합계(score_info.SURVEY)와 선행연구 5점에서 다시 계산해 같은지 확인
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from routers.score_info import RESPONDENTS, SURVEY

    base = {k: grade.PAPER_TOP if k in grade.PAPER else total / RESPONDENTS for k, (_, total) in SURVEY.items()}
    lo, hi = min(base.values()), max(base.values())
    assert set(base) == set(grade.WEIGHTS)
    for k, b in base.items():
        assert grade.WEIGHTS[k] == round(1 + 9 * (b - lo) / (hi - lo), 2), k


def test_survey_part_b_direction_matches_weights():
    # 설문 파트 B: 다수 응답과 가중치 합의 방향이 같아야 한다
    w = grade.WEIGHTS
    b1 = w['폐기물 용기'] + w['위생모·마스크·위생복'] + w['건강진단 미실시']
    b3 = w['위생모·마스크·위생복'] + w['건강진단 미실시']
    assert w['이물: 금속·유리 등'] > b1                                  # B1: 이물 쪽 45명 / 반대 18명
    assert w['이물: 비닐·플라스틱·머리카락·벌레 등'] > b3                # B3: 이물 쪽 50명 / 반대 14명


def test_weights_cover_every_scored_category_in_classifier():
    # classify5·build_db 가 만드는 위생 소분류는 WEIGHTS 또는 EXCLUDED 중 한 곳에 꼭 있어야 한다
    from classify5 import RULES

    made = {b for a, b, _ in RULES if a != '위생 무관'}
    made -= {'이물 혼입', '재사용·비위생 취급'}                 # refine() 이 아래 5개로 다시 나눔
    made |= {'이물: 금속·유리 등', '이물: 비닐·플라스틱·머리카락·벌레 등', '이물: 재질 미확인',
             '음식 재사용', '위생적 취급 위반'}

    assert made == set(grade.WEIGHTS) | grade.EXCLUDED
    assert len(grade.WEIGHTS) == 15


# ── grade.py: 백분위 ──
def test_percentiles_share_of_stores_at_or_below():
    result = grade.percentiles({'a': 3.0, 'b': 3.0, 'c': 6.0, 'd': 10.0})

    assert result == {'a': 50.0, 'b': 50.0, 'c': 75.0, 'd': 100.0}


def test_percentiles_single_store_and_empty():
    assert grade.percentiles({'a': 3.0}) == {'a': 100.0}
    assert grade.percentiles({}) == {}


# ── build_scores.py: 임시 DB ──
@pytest.fixture
def con(tmp_path):
    with closing(sqlite3.connect(tmp_path / 'test.sqlite')) as connection:
        connection.executescript('''
            CREATE TABLE stores (관리번호 TEXT, 구 TEXT, 영업상태 TEXT);
            CREATE TABLE coverage (구 TEXT, 자료범위 TEXT);
            CREATE TABLE violations (관리번호 TEXT, 소분류 TEXT, 처분일 TEXT, 위생 INTEGER);
            INSERT INTO coverage VALUES
                ('강동구', '전체'), ('용산구', '전체'),
                ('관악구', '과태료 미제공'), ('금천구', '영업정지 이상만');
            INSERT INTO stores VALUES
                ('full-low', '강동구', '영업/정상'),
                ('full-mid', '용산구', '영업/정상'),
                ('full-high', '강동구', '영업/정상'),
                ('full-edu-only', '강동구', '영업/정상'),
                ('full-clean', '강동구', '영업/정상'),
                ('full-closed', '강동구', '폐업'),
                ('gwanak', '관악구', '영업/정상'),
                ('geumcheon', '금천구', '영업/정상'),
                ('outside', '송파구', '영업/정상');
            INSERT INTO violations VALUES
                ('full-low', '폐기물 용기', '2025-04-01', 1),
                ('full-low', '위생교육 미이수', '2025-05-01', 1),
                ('full-low', '청소년 주류', '2025-06-01', 0),
                ('full-low', '이물: 금속·유리 등', '2023-12-31', 1),
                ('full-mid', '이물: 비닐·플라스틱·머리카락·벌레 등', '2025-04-01', 1),
                ('full-high', '조리장 위생불량·불결', '2025-04-01', 1),
                ('full-high', '조리장 위생불량·불결', '2025-09-01', 1),
                ('full-edu-only', '위생교육 미이수', '2025-04-01', 1),
                ('full-closed', '이물: 금속·유리 등', '2025-04-01', 1),
                ('gwanak', '이물: 금속·유리 등', '2025-04-01', 1),
                ('geumcheon', '이물: 금속·유리 등', '2025-04-01', 1),
                ('outside', '이물: 금속·유리 등', '2025-04-01', 1),
                (NULL, '이물: 금속·유리 등', '2025-04-01', 1);
        ''')
        yield connection


def read_scores(con):
    return {k: (s, p) for k, s, p in con.execute('SELECT 관리번호, 점수, 백분위 FROM scores')}


def test_build_scores_and_ranks_all_scored_stores(con):
    build_scores.build(con, W)

    scores = read_scores(con)
    # 점수 산출된 5곳 [3, 6, 8.5, 8.5, 10] 끼리 백분위 (11-29: 14개 구 전체)
    assert scores == {
        'full-low': (3.0, 20.0),                     # 위생교육·위생 무관·2023년 기록은 빠짐
        'full-mid': (6.0, 40.0),
        'full-high': (10.0, 100.0),                  # 같은 위반 다른 날 2회 → ×2
        'gwanak': (8.5, 80.0),                       # '전체'가 아닌 구도 백분위 있음
        'geumcheon': (8.5, 80.0),                    # 같은 점수는 같은 백분위
    }


def test_build_percentile_includes_other_gu(con):
    # 금천·관악의 8.5점도 비교 대상 → full-mid 는 2/5 = 40.0 (7개 구끼리였다면 66.7)
    build_scores.build(con, W)

    assert read_scores(con)['full-mid'][1] == pytest.approx(40.0)


def test_build_skips_stores_without_scored_violations(con):
    build_scores.build(con, W)

    scores = read_scores(con)
    for store in ('full-edu-only', 'full-clean', 'full-closed', 'outside'):
        assert store not in scores


def test_build_replaces_previous_table(con):
    build_scores.build(con, W)
    con.execute("DELETE FROM violations WHERE 관리번호 = 'full-high'")
    build_scores.build(con, W)

    scores = read_scores(con)
    assert 'full-high' not in scores
    assert scores['full-mid'] == (6.0, 50.0)       # [3, 6, 8.5, 8.5] 중 2곳 이하


def test_build_refuses_empty_weights_and_keeps_db_untouched(con):
    with pytest.raises(ValueError, match='설문 평균'):
        build_scores.build(con, {**W, '폐기물 용기': None})

    assert not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'scores'").fetchall()


def test_failed_rebuild_keeps_previous_scores_and_evaluation(con):
    build_scores.build(con, W)
    previous_scores = read_scores(con)
    previous_evaluated = con.execute('SELECT 관리번호 FROM score_evaluated ORDER BY 관리번호').fetchall()
    con.execute("INSERT INTO stores VALUES ('full-low', '강동구', '영업/정상')")
    with pytest.raises(sqlite3.IntegrityError):
        build_scores.build(con, W)
    assert read_scores(con) == previous_scores
    assert con.execute('SELECT 관리번호 FROM score_evaluated ORDER BY 관리번호').fetchall() == previous_evaluated

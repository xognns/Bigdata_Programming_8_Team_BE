"""점수 계산 결과를 검색과 상세에서 같은 상태값으로 전달한다."""

def score_status(score, coverage, evaluated):
    if not evaluated:
        return 'DATA_NOT_READY'
    if score is not None:
        return 'AVAILABLE'
    if coverage == '전체':
        return 'NO_SCORABLE_RECORD'
    return 'INSUFFICIENT_COVERAGE'

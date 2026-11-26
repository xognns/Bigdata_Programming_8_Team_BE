# 통합 DB 만들기: hygiene.db (SQLite)
#   stores       : 서울 일반·휴게음식점 전체 (행안부 인허가, 기준 키 = 관리번호)
#   license_map  : 인허가번호(11자리) ↔ 관리번호 연결표 (매칭 방법 포함)
#   violations   : 위반 기록 (정보공개청구 구별 대장 + 식약처 공개 처분 I2630 서울분)
#   coverage     : 서비스 14개 구별 자료 범위
# pkl 파일은 우리 스크립트가 만든 것(seoul_licenses.pkl, foi/*.pkl)만 읽을 것. 남이 준 pkl은 열지 말 것(보안).
# 사용 (data 폴더에서): python ../build/build_db.py
#   먼저 필요: seoul_licenses.pkl (load_licenses.py), foi/*.pkl (foi_read.py), i2630.json (fetch_i2630.py 또는 드라이브)
import os, re, json, glob, pickle, sqlite3, collections as C
from match_disp_fn import base, nm
from classify5 import cls, refine

DB = 'hygiene.db'
PUB = ('영업정지', '과징금', '영업허가·등록취소', '허가취소')   # 식품위생법상 공표 대상(영업정지 이상)
FDA = {'이물: 금속·유리 등': '직접 위험', '이물: 비닐·플라스틱·머리카락·벌레 등': '직접 위험', '이물: 재질 미확인': '직접 위험',
       '소비·유통기한 경과': '직접 위험', '부패·변질·보관 온도': '직접 위험',
       '위해식품·기준규격 부적합': '직접 위험', '음식 재사용': '직접 위험', '위생적 취급 위반': '직접 위험',
       '무표시·무신고 식품 사용': '기반',
       '건강진단 미실시': '기반', '해충·설치류': '기반', '동물 출입': '기반', '조리장 위생불량·불결': '기반',
       '위생교육 미이수': '기반(행정 기한)', '위생모·마스크·위생복': '일반', '폐기물 용기': '일반',
       '시설기준 위반(내용 불명)': '일반'}

# 서비스 14개 구와 구별 자료 범위 (2026-11-26 팀 결정)
#   전체          : 과태료·시정명령·영업정지 이상 모두, 가게 연결 가능
#   과태료 미제공 : 시정명령·영업정지 이상 (관악구는 과태료를 주지 않음)
#   영업정지 이상만: 구가 영업정지 이상만 줬거나, 과태료·시정명령에 업소명이 없어(가림 포함) 가게를 알 수 없음
COVER = {'강동구': '전체', '광진구': '전체', '용산구': '전체', '은평구': '전체', '중랑구': '전체', '양천구': '전체', '노원구': '전체',
         '관악구': '과태료 미제공',
         '금천구': '영업정지 이상만', '서대문구': '영업정지 이상만', '도봉구': '영업정지 이상만',
         '성북구': '영업정지 이상만', '마포구': '영업정지 이상만', '성동구': '영업정지 이상만'}
WHY = {'금천구': '구에서 영업정지 이상만 제공', '서대문구': '구에서 영업정지 이상만 제공', '도봉구': '구에서 영업정지 이상만 제공',
       '성북구': '과태료·시정명령 자료에 업소명·주소 없음', '마포구': '모든 자료에 업소명·주소 없음 → 식약처 공개 처분만',
       '성동구': '업소명·주소·인허가번호가 가려져 있음 → 식약처 공개 처분만', '관악구': '과태료 자료 미제공'}

def gu_of(a):
    m = re.match(r'서울(?:특별시)?\s+(\S+구)', a or '')
    return m.group(1) if m else None

if os.path.exists(DB): os.remove(DB)
con = sqlite3.connect(DB)
con.executescript('''
CREATE TABLE stores(
  관리번호 TEXT PRIMARY KEY, 사업장명 TEXT, 구분 TEXT, 업태 TEXT, 구 TEXT,
  도로명주소 TEXT, 지번주소 TEXT, 영업상태 TEXT, 인허가일자 TEXT, 폐업일자 TEXT,
  면적 REAL, x REAL, y REAL);
CREATE TABLE license_map(
  인허가번호 TEXT, 관리번호 TEXT, 방법 TEXT, 출처 TEXT, PRIMARY KEY(인허가번호, 관리번호));
CREATE TABLE coverage(
  구 TEXT PRIMARY KEY, 자료범위 TEXT, 설명 TEXT, 시작 TEXT, 끝 TEXT);
CREATE TABLE violations(
  id INTEGER PRIMARY KEY, 출처 TEXT, 구 TEXT, 인허가번호 TEXT, 관리번호 TEXT, 매칭방법 TEXT,
  원본업소명 TEXT, 원본주소 TEXT, 처분일 TEXT, 처분 TEXT, 공개 INTEGER,
  대분류 TEXT, 소분류 TEXT, FDA단계 TEXT, 위생 INTEGER, 원문 TEXT);
''')

# 1) stores: 서울 일반·휴게 전체
L = pickle.load(open('seoul_licenses.pkl', 'rb'))
num = lambda v: float(v) if str(v or '').strip() not in ('', '-') else None
S = [x for x in L if (x['도로명주소'] or x['지번주소'] or '').startswith('서울')]
con.executemany('INSERT OR IGNORE INTO stores VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)', [
    (x['관리번호'], x['사업장명'], x['구분'], x['업태구분명'], gu_of(x['도로명주소'] or x['지번주소']),
     x['도로명주소'], x['지번주소'].strip(), x['영업상태명'], x['인허가일자'], x['폐업일자'] or None,
     num(x['시설총규모']), num(x['좌표정보(X)']), num(x['좌표정보(Y)'])) for x in S])

# 주소 색인 (FOI 와 I2630 매칭에 공용)
A = C.defaultdict(list)
for x in S:
    if x['도로명주소']: A[base(x['도로명주소'])].append(x)
live = lambda y, d: (y['인허가일자'] or '0') <= d and (not y['폐업일자'] or y['폐업일자'] >= d)
def match(addr, name, lic, day):
    """주소(base) 후보 중에서 고르기. 상호가 같으면 우선, 그다음 인허가 연도(관리번호 3번째 칸 = 인허가번호 앞 4자리)·처분일 당시 영업 여부로 순위."""
    c = A.get(base(addr), []); n = nm(name)
    yr = lambda x: x['관리번호'].split('-')[2:3] == [lic[:4]]
    rank = lambda x: (yr(x) and live(x, day), yr(x), live(x, day))
    if n:
        h = [x for x in c if nm(x['사업장명']) == n] or [x for x in c if n[:3] and n[:3] in nm(x['사업장명'])]
        if h: return max(h, key=rank), '상호'
    lv = [x for x in c if live(x, day)]
    for cand in ([x for x in lv if yr(x)], lv):
        if len(cand) == 1: return cand[0], '주소+시점'
    return None, None

rows = []
# 2) 정보공개청구 대장 (foi_read.py 결과)
for f in sorted(glob.glob('foi/*.pkl')):
    g = os.path.basename(f)[:-4]
    for r in pickle.load(open(f, 'rb')):
        a, b = cls(r['위반내용']); b = refine(b, r['위반내용'], r['처분']); h, how = match(r['주소'], r['업소명'] if r.get('_how') != '주소+시점' else '', r['인허가번호'], r['처분일자'])
        if not h and r['_h']: h, how = r['_h'], r.get('_how')
        rows.append(('정보공개청구', g, r['인허가번호'] or None, h['관리번호'] if h else None, how,
                     r['업소명'], r['주소'] or r.get('지번'), r['처분일자'], r['처분'], int(r['처분'] in PUB),
                     a, b, FDA.get(b, '-'), int(a in ('음식', '사람', '구조·환경', '관리·서류')), r['위반내용']))
# 3) 식약처 공개 처분(I2630) 서울 일반·휴게 (시설 멸실 영업소폐쇄 포함, 원문은 개인정보가 섞일 수 있어 저장 안 함)
for x in json.load(open('i2630.json')):
    if x['INDUTY_CD_NM'] not in ('일반음식점', '휴게음식점') or not x['ADDR'].startswith('서울'): continue
    d = f"{x['DSPS_DCSNDT'][:4]}-{x['DSPS_DCSNDT'][4:6]}-{x['DSPS_DCSNDT'][6:8]}"
    a, b = cls(x['VILTCN']); b = refine(b, x['VILTCN'], x['DSPS_TYPECD_NM']); h, how = match(x['ADDR'], x['PRCSCITYPOINT_BSSHNM'], x['LCNS_NO'], d)
    rows.append(('식약처 공개(I2630)', gu_of(x['ADDR']), x['LCNS_NO'], h['관리번호'] if h else None, how,
                 x['PRCSCITYPOINT_BSSHNM'], x['ADDR'], d, x['DSPS_TYPECD_NM'], 1,
                 a, b, FDA.get(b, '-'), int(a in ('음식', '사람', '구조·환경', '관리·서류')), None))

# 같은 처분이 두 출처에 다 있으면(정보공개청구 대장에 영업정지가 이미 있음) 정보공개청구 쪽만 남김
# (노원구처럼 인허가번호가 없으면 연결된 관리번호 + 처분일로 비교)
seen = {(r[2], r[7]) for r in rows if r[0] == '정보공개청구' and r[2]} | {(r[3], r[7]) for r in rows if r[0] == '정보공개청구' and r[3]}
rows = [r for r in rows if r[0] == '정보공개청구' or ((r[2], r[7]) not in seen and (r[3], r[7]) not in seen)]
con.executemany('INSERT INTO violations(출처,구,인허가번호,관리번호,매칭방법,원본업소명,원본주소,처분일,처분,공개,대분류,소분류,FDA단계,위생,원문) '
                'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', rows)
# 4) 연결표
con.execute('''INSERT OR IGNORE INTO license_map SELECT DISTINCT 인허가번호, 관리번호, 매칭방법, 출처
               FROM violations WHERE 관리번호 IS NOT NULL AND 인허가번호 IS NOT NULL''')
# 5) 구별 자료 범위표 (/about 과 백분위 계산에서 씀)
con.executemany('INSERT INTO coverage VALUES (?,?,?,?,?)', [
    (g, c, WHY.get(g, '과태료·시정명령·영업정지 이상 모두 제공'),
     *con.execute('SELECT MIN(처분일), MAX(처분일) FROM violations WHERE 구 = ?', (g,)).fetchone()) for g, c in COVER.items()])
con.executescript('''
CREATE INDEX v_store ON violations(관리번호); CREATE INDEX v_lic ON violations(인허가번호);
CREATE INDEX s_gu ON stores(구); CREATE INDEX s_addr ON stores(도로명주소);''')
con.commit()

q = lambda s: con.execute(s).fetchall()
print('stores', q('select count(*), sum(영업상태="영업/정상") from stores')[0])
print('violations', q('select 출처, count(*), sum(관리번호 is not null) from violations group by 출처'))
print('coverage', q('select 구, 자료범위, 시작, 끝 from coverage'))
print('구별', q('select 구, count(*), sum(관리번호 is not null) from violations where 출처="정보공개청구" group by 구'))
print('license_map', q('select count(*), count(distinct 인허가번호), count(distinct 관리번호) from license_map')[0])
print('인허가번호 하나에 관리번호 여러 개', q('select count(*) from (select 인허가번호 from license_map group by 1 having count(distinct 관리번호)>1)')[0])
print('관리번호 하나에 인허가번호 여러 개', q('select count(*) from (select 관리번호 from license_map group by 1 having count(distinct 인허가번호)>1)')[0])
print('처분 기록 있는 가게 중 지금 영업 중', q('''select count(distinct v.관리번호), sum(s.영업상태="영업/정상") from
      (select distinct 관리번호 from violations where 관리번호 is not null and 위생=1) v join stores s using(관리번호)''')[0])
con.close(); print('size MB', round(os.path.getsize(DB) / 1e6, 1))

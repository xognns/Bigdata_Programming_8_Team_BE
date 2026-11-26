# 정보공개청구 결과 파일(구별 xls/xlsx, 시트 여러 개 가능) 읽기 → 처분 정규화, 위반 사유 분류(A~E·공간/영업자), 인허가 매칭, 저장
# 사용 (data 폴더에서): python ../build/foi_read.py foi/강동구.xls   (파일 이름 = 구 이름)
#                      python ../build/foi_read.py foi/성북구        (파일이 여러 개인 구는 폴더째로. 폴더 이름 = 구 이름)
import sys,os,re,pickle,datetime,glob,collections as C
from match_disp_fn import base,nm
f=sys.argv[1].rstrip('/'); gu=os.path.basename(f).split('.')[0]
FILES=sorted(glob.glob(os.path.join(f,'*.xls*'))) if os.path.isdir(f) else [f]
ALIAS={'처분일자':['처분일자','행정처분일자'],'인허가번호':['인허가번호'],'업소명':['업소명','상호'],
       '주소':['소재지(도로명)','소재지주소','도로명주소'],'지번':['소재지(지번)'],
       '처분명':['처분명','행정처분구분','처분내용'],'위반내용':['위반내용','위반사항','위반내용(법령)']}   # 성동구는 위반내용과 법령이 한 칸
def sheets(f):
    if f.endswith('.xlsx'):
        import openpyxl
        for ws in openpyxl.load_workbook(f,read_only=True,data_only=True).worksheets: yield [list(r) for r in ws.iter_rows(values_only=True)]
    else:
        import xlrd; b=xlrd.open_workbook(f)
        for s in b.sheets(): yield [s.row_values(i) for i in range(s.nrows)]
def day(v):
    if isinstance(v,datetime.datetime): return v.date().isoformat()
    if isinstance(v,float):
        import xlrd; return xlrd.xldate_as_datetime(v,0).date().isoformat()
    return re.sub(r'[./]','-',str(v or '').strip())[:10]
R=[]
for rows in (rows for ff in FILES for rows in sheets(ff)):
    # 제목 줄 = '인허가번호' 또는 '업소명' 칸이 있는 줄 (노원구는 인허가번호 열이 없음)
    hi=next((i for i,r in enumerate(rows[:10]) if {'인허가번호','업소명'} & {str(c).strip() for c in r}),None)
    if hi is None: continue
    H=[str(h or '').strip() for h in rows[hi]]
    col={k:next((H.index(a) for a in al if a in H),None) for k,al in ALIAS.items()}
    g=lambda r,k:(r[col[k]] if col[k] is not None and col[k]<len(r) else '')
    for r in rows[hi+1:]:
        if not g(r,'인허가번호') and not g(r,'업소명'): continue   # 가게를 알 수 없는 줄은 버림
        x={k:g(r,k) for k in ALIAS}
        x['처분일자']=day(x['처분일자']); x['인허가번호']=str(x['인허가번호']).replace('.0','').strip()
        for k in ('업소명','주소','지번','처분명','위반내용'): x[k]=str(x[k] if x[k] is not None else '').replace('.0','') .strip() if k=='업소명' else str(x[k] or '').strip()
        x['소재지(도로명)']=x['주소']
        R.append(x)
def kind(p):
    if '영업정지' in p and '갈음' not in p: return '영업정지'
    if '과징금' in p: return '과징금'
    if '과태료' in p: return '과태료'
    if '시정' in p: return '시정명령'
    if '개수' in p: return '시설개수명령'
    if '폐쇄' in p: return '영업소폐쇄'
    if '취소' in p: return '허가취소'
    if '경고' in p: return '경고'
    return p or '기타'
SUB=[('A','음식 이물',r'이물|혼입'),('A','유통·소비기한',r'기한|유통'),('A','부패·변질·보관기준',r'부패|변질|실온|보관기준|보관 기준|냉장|냉동'),('A','취급기준',r'취급 기준|취급기준|재사용|재활용|식품용 기구|법 제3조'),('A','위해식품·기준규격',r'위해식품|대장균|세균|기준.?규격|법 제4조|법 제7조'),
     ('B','조리장 위생불량',r'조리장.*(위생|불량|불결|청결)|위생상태 불량|위생불량|불결|청결|위생적 취급|비위생'),('B','해충·설치류',r'해충|설치류|쥐|방충'),('B','동물 출입',r'동물'),('B','폐기물용기',r'폐기물'),('B','외부 조리식품',r'외부 조리'),
     ('S','위생모·마스크',r'위생모|마스크|위생복'),
     ('C','건강진단',r'건강진단|건강검진'),('D','위생교육',r'위생교육'),
     ('E','청소년 주류',r'청소년'),('E','영업장 외·무단확장',r'영업장 ?외|확장|면적'),('E','노래·유흥',r'노래|유흥|음향|춤|반주|공연|접객'),('E','시설멸실·폐업',r'멸실|철거|폐업|철수'),('E','가격·원산지 표시',r'가격|원산지|표시'),('E','시설기준(내용 불명)',r'시설기준|시설개수명령|법 제36조'),('E','신고·변경',r'신고|변경|간판|명의'),('E','기타 영업',r'.')]
def cls(t):
    for g_,k,p in SUB:
        if re.search(p,t): return g_,k
    return 'E','미기재'
for r in R:
    r['처분']=kind(r['처분명']); r['군'],r['사유']=cls(r['위반내용'])
    m=re.findall(r'(\d)차',r['위반내용']); r['차']=max(map(int,m)) if m else 1
    r['대상']='공간' if r['군'] in 'ABS' else ('영업자' if r['군'] in 'CD' else '무관')
# 인허가 매칭: 주소(도로명 base, 없으면 지번) + 상호. 상호가 없는 구(광진)는 주소 + 처분일 당시 영업 + 인허가번호 앞 4자리(연도)로 좁힘
L=pickle.load(open('seoul_licenses.pkl','rb'))
A=C.defaultdict(list); J=C.defaultdict(list)
jb=lambda a:re.sub(r'\s+',' ',re.sub(r'\(.*?\)','',a or '')).strip().split(' ')[:5]
for x in L:
    if gu in (x['도로명주소'] or '') : A[base(x['도로명주소'])].append(x)
    if gu in (x['지번주소'] or ''): J[' '.join(jb(x['지번주소'])[2:4])].append(x)
live=lambda y,d:(y['인허가일자'] or '0')<=d and (not y['폐업일자'] or y['폐업일자']>=d)
yr=lambda y:(y['관리번호'].split('-')[2] if y['관리번호'].count('-')>=3 else (y['인허가일자'] or '')[:4])
for r in R:
    c=A.get(base(r['주소']),[]) if r['주소'] else J.get(' '.join(jb(r['지번'])[2:4]),[])
    n=nm(r['업소명']); y4=r['인허가번호'][:4]; hit=[]; how=''
    if n:
        hit=[x for x in c if nm(x['사업장명'])==n] or [x for x in c if n[:3] and n[:3] in nm(x['사업장명'])]; how='상호'
    if not hit:
        lv=[x for x in c if live(x,r['처분일자'])]
        for cand in ([x for x in lv if yr(x)==y4], [x for x in lv if (x['인허가일자'] or '')[:4]==y4], lv):
            if len(cand)==1: hit=cand; how='주소+시점'; break
            if len(cand)>1 and not n: how='주소 후보 여러 개'
    r['_h']=hit[0] if hit else None; r['_how']=how if hit else (how or '주소 없음')
    if not r['업소명'] and r['_h']: r['업소명']=r['_h']['사업장명']
print(gu,len(R),'건',min(r['처분일자'] for r in R),'~',max(r['처분일자'] for r in R),'| 업소',len({r['인허가번호'] for r in R}),'| 인허가 매칭',sum(bool(r['_h']) for r in R),C.Counter(r['_how'] for r in R))
print(' 처분',C.Counter(r['처분'] for r in R).most_common())
print(' 군',sorted(C.Counter(r['군'] for r in R).items()))
print(' 사유',C.Counter((r['군'],r['사유']) for r in R).most_common(25))
pickle.dump(R,open(os.path.join(os.path.dirname(f),gu+'.pkl'),'wb'))

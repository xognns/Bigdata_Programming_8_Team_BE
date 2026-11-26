import re
def base(a):
    a=(a or '').replace('　',' ')
    a=re.sub(r'\(.*?\)','',a); a=a.split(',')[0]
    m=re.match(r'^(.*?[가-힣0-9]+(?:로|길|대로)\s*\d+(?:-\d+)?)',a)
    s=m.group(1) if m else a
    s=re.sub(r'\s+',' ',s).strip()
    s=re.sub(r'^(서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충청북|충청남|전라북|전북|전라남|경상북|경상남|제주)\S*','',s).strip()
    return s
def nm(s): return re.sub(r'[\s\(\)\[\]·.,\-_]','',s or '').lower()

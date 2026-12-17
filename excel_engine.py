"""Auditable adaptive Excel reader for purchasing sources.

Public API: extract_excel(blob, filename, max_rows=500000) -> (rows, issues).
No external AI calls; unknown headers are suggested for review, not silently accepted.
"""
from __future__ import annotations
import io
import re
import unicodedata
from collections import Counter
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

FIELDS = {
 'code':['malzeme kodu','material code','part number','part no','part nr','drawing nr','drawing number','product code','item code','sku','article number','ürün kodu','urun kodu','stok kodu','material id','material number'],
 'material_no':['malzeme no','malzeme numarası','sap material','sap no','sap code'],
 'name':['malzeme sınıfı','malzeme adı','material class','material group','material description','part name','product name','item description','description','ürün adı','urun adi','malzeme tanımı'],
 'supplier':['firma','tedarikçi','supplier','supplier name','vendor','vendor name','firma adı','vendor code','tedarikçi adı','manufacturer','üretici'],
 'qty':['net alım','net alım miktarı','net purchase','net purchased quantity','purchase qty','purchase quantity','net quantity','net volume','purchased pcs','alım miktarı','satınalma miktarı','quantity purchased'],
 'month':['dönem','ay','month','period','purchase month','accounting period','posting month'],
 'year':['yıl','year','fiscal year','purchase year','calendar year'],
 'date':['tarih','date','posting date','purchase date','document date','transaction date'],
 'price':['unit price','price per piece','birim fiyat','net price','purchase price','quoted price','price','total cost','piece price','unit cost'],
 'eur':['unit price eur','price eur','eur price','eur/pcs','eur/adet','unit price €','price €'],
 'usd':['unit price usd','price usd','usd price','usd/pcs','unit price $','price $'],
 'try':['unit price try','price try','tl price','try/pcs','unit price tl','price tl'],
 'currency':['currency','curr','para birimi','döviz','currency code'],
 'unit':['unit','uom','price unit','ölçü birimi','birim'],
 'eau':['eau','annual volume','requested volume year','yearly volume'],
 'tool':['tool cost','tooling cost','kalıp maliyeti'],
}
MONTH_NAMES=['ocak','subat','mart','nisan','mayis','haziran','temmuz','agustos','eylul','ekim','kasim','aralik']
MONTH_EN=['january','february','march','april','may','june','july','august','september','october','november','december']
MONTH_MAP={**{m:i+1 for i,m in enumerate(MONTH_NAMES)},**{m:i+1 for i,m in enumerate(MONTH_EN)}}
MONTH_MAP.update({'jan':1,'feb':2,'mar':3,'apr':4,'jun':6,'jul':7,'aug':8,'sep':9,'sept':9,'oct':10,'nov':11,'dec':12})

def norm(v):
 if v is None:return ''
 s=str(v).strip().casefold().replace('ı','i').replace('₺','try').replace('€',' eur ').replace('$',' usd ')
 s=''.join(c for c in unicodedata.normalize('NFKD',s) if not unicodedata.combining(c))
 s=re.sub(r'[^a-z0-9]+',' ',s)
 return ' '.join(s.split())

CANON={field:{norm(v) for v in vals}|{norm(field)} for field,vals in FIELDS.items()}

def amount(v):
 if v is None or isinstance(v,bool):return None
 if isinstance(v,(int,float,Decimal)):
  try:
   d=Decimal(str(v));return d if d.is_finite() else None
  except InvalidOperation:return None
 s=str(v).strip().replace('\u00a0','').replace(' ','').replace("'",'')
 s=re.sub(r'(?i)(EUR|USD|TRY|EURO|TL|PCS|ADET)$','',s).strip()
 if not re.fullmatch(r'[+-]?[0-9.,]+',s):return None
 if ',' in s and '.' in s:
  s=s.replace('.','').replace(',','.') if s.rfind(',')>s.rfind('.') else s.replace(',','')
 elif ',' in s:
  s=s.replace(',','.') if s.count(',')==1 and len(s.split(',')[-1])!=3 else s.replace(',','')
 elif '.' in s and s.count('.')>1:s=s.replace('.','')
 try:
  d=Decimal(s);return d if d.is_finite() else None
 except InvalidOperation:return None

def year_of(v):
 if isinstance(v,(datetime,date)):return v.year
 try:
  n=int(float(v));return n if 2000<=n<=2100 and str(v).strip().replace('.0','').isdigit() else None
 except (ValueError,TypeError):return None

def month_of(v):
 if isinstance(v,(datetime,date)):return v.month
 t=norm(v)
 if t in MONTH_MAP:return MONTH_MAP[t]
 try:
  f=float(str(v).replace(',','.'))
  if f.is_integer() and 1<=f<=12:return int(f)
 except (ValueError,TypeError):pass
 return None

def date_parts(v):
 if isinstance(v,(date,datetime)):return v.year,v.month
 s=str(v or '').strip()
 for pattern in ('%Y-%m-%d','%d.%m.%Y','%d/%m/%Y','%Y/%m/%d'):
  try:
   d=datetime.strptime(s,pattern);return d.year,d.month
  except ValueError:pass
 return None,None

def field_scores(header):
 """Exact match first, then conservative token/character similarity."""
 text=norm(header)
 if not text or len(text)>85:return {}
 scores={}
 for field,variants in CANON.items():
  if text in variants:scores[field]=1.0;continue
  # 'Net Alım (Adet)' should match net alım; avoid generic single-token matches.
  for v in variants:
   if len(v)<5:continue
   a=set(text.split());b=set(v.split())
   overlap=len(a&b)/len(b) if b else 0
   if v in text and (text.startswith(v+' ') or text.endswith(' '+v)):
    score=.90
   elif len(b)>=2 and overlap==1 and len(a)<=len(b)+3:
    score=.87
   elif len(text)>=7 and len(v)>=7:
    score=.78*SequenceMatcher(None,text,v).ratio()
   else:score=0
   if score>=.74:scores[field]=max(scores.get(field,0),score)
 return scores

def infer_type(values):
 present=[v for v in values if v is not None and str(v).strip()]
 if not present:return 'empty'
 n=len(present)
 if sum(year_of(v) is not None for v in present)/n>.85:return 'year'
 if sum(month_of(v) is not None for v in present)/n>.85:return 'month'
 if sum(amount(v) is not None for v in present)/n>.85:return 'number'
 if sum(date_parts(v)[0] is not None for v in present)/n>.85:return 'date'
 return 'text'

def header_candidates(grid):
 """Score up to three consecutive header rows with data type checks."""
 candidates=[]
 for r in range(min(150,len(grid))):
  for height in (1,2,3):
   if r+height>len(grid):continue
   width=max(len(row) for row in grid[r:r+height])
   headers=[' '.join(str(grid[rr][col]) for rr in range(r,r+height) if col<len(grid[rr]) and grid[rr][col] is not None).strip() for col in range(width)]
   byfield={};ambiguities=[]
   for col,h in enumerate(headers):
    scores=field_scores(h)
    if not scores:continue
    top=sorted(scores.items(),key=lambda x:x[1],reverse=True)
    field,confidence=top[0]
    if len(top)>1 and top[0][1]-top[1][1]<.08:
     ambiguities.append({'column':get_column_letter(col+1),'header':h,'choices':top[:2]});continue
    if field not in byfield or confidence>byfield[field][1]:byfield[field]=(col,confidence,h)
   keys=set(byfield)
   identity=bool(keys&{'code','material_no','name'})
   volume={'supplier','qty'}.issubset(keys) and (('year' in keys and 'month' in keys) or 'date' in keys) and identity
   price='supplier' in keys and bool(keys&{'price','eur','usd','try'}) and identity
   if not(volume or price):continue
   mode='VOLUME' if volume else 'PRICE'
   required=['supplier','qty'] if volume else ['supplier']
   score=sum(v[1] for v in byfield.values())+2*sum(k in keys for k in required)-len(ambiguities)*.5
   candidates.append((score,r,height,mode,byfield,ambiguities))
 return sorted(candidates,key=lambda x:x[0],reverse=True)

def value_role(value):
 """Classify a cell without treating numeric-looking identifiers as quantities."""
 if value is None or not str(value).strip():return 'empty'
 if isinstance(value,(datetime,date)):return 'date'
 text=str(value).strip()
 if re.fullmatch(r'\d{5,}(?:\.0)?',text):return 'factory_id'
 if re.fullmatch(r'(?=.*[A-Za-z])[A-Za-z0-9._/-]{3,}',text) and any(c.isdigit() for c in text):return 'part_id'
 if re.fullmatch(r'[0-9]+(?:[.][0-9]+){2,}',text):return 'part_id'
 if date_parts(value)[0] is not None:return 'date'
 if year_of(value) is not None:return 'year'
 if month_of(value) is not None:return 'month'
 if amount(value) is not None:return 'number'
 if len(text.split())>=2 or len(text)>22:return 'description'
 return 'text'

def semantic_columns(grid,start,height,columns):
 """Reassess header-based identity mapping against actual cell distributions.

 Returns a mapping and review notes. Never infers that two different identifiers
 denote the same material. Original columns remain in source_fields.
 """
 mapping={k:v[0] for k,v in columns.items()}
 width=max((len(r) for r in grid),default=0)
 profiles={}
 for col in range(width):
  values=[r[col] for r in grid[start+height:start+height+100] if col<len(r) and r[col] is not None and str(r[col]).strip()]
  if not values:continue
  kinds=Counter(value_role(v) for v in values)
  profiles[col]={k:round(n/len(values),3) for k,n in kinds.items()}
 notes=[]
 identity_cols=set(mapping.get(k) for k in ('code','material_no','name') if k in mapping)
 # A misleading "Malzeme Kodu" header can contain descriptions; a numeric
 # "Malzeme No" can be the actual factory identifier. Keep both separately.
 for col in identity_cols:
  profile=profiles.get(col,{})
  if profile.get('description',0)>=.65:
   if mapping.get('name')!=col:
    notes.append({'column':get_column_letter(col+1),'reason':'HEADER_CONTENT_CONFLICT_DESCRIPTION'})
   if mapping.get('code')==col: mapping.pop('code',None)
   if mapping.get('material_no')==col:mapping.pop('material_no',None)
   mapping['name']=col
  elif profile.get('factory_id',0)>=.7:
   if mapping.get('code')==col:mapping.pop('code',None)
   mapping['material_no']=col
  elif profile.get('part_id',0)>=.65:
   if mapping.get('name')==col:mapping.pop('name',None)
   mapping['code']=col
 # Recover missing identity roles from remaining content columns, only when
 # a clear majority of sampled values supports the hypothesis.
 for role,kind in [('material_no','factory_id'),('code','part_id'),('name','description')]:
  if role in mapping:continue
  choices=[(p.get(kind,0),c) for c,p in profiles.items() if c not in mapping.values() and p.get(kind,0)>=.8]
  choices.sort(reverse=True)
  if choices and (len(choices)==1 or choices[0][0]-choices[1][0]>=.15):
   mapping[role]=choices[0][1]
   notes.append({'column':get_column_letter(choices[0][1]+1),'reason':'INFERRED_FROM_VALUES','role':role})
 # Guard: identifiers are not quantities, even if represented by Excel numbers.
 for role in ('qty','price','eur','usd','try'):
  col=mapping.get(role)
  if col is not None and profiles.get(col,{}).get('factory_id',0)>=.9:
   notes.append({'column':get_column_letter(col+1),'reason':'NUMERIC_IDENTIFIER_NOT_AMOUNT','role':role})
   mapping.pop(role,None)
 return mapping,profiles,notes

def extract_excel(blob,filename,max_rows=500000,schema_memory=None,source_type=""):
 """Returns existing storage-compatible records and explicit diagnostic issues.

    Unknown schema is never coerced to a price/volume source.
 """
 rows=[];issues=[]
 wb=load_workbook(io.BytesIO(blob),read_only=True,data_only=True)
 try:
  for ws in wb.worksheets:
   if ws.max_row>max_rows:
    issues.append({'sheet':ws.title,'reason':'ROW_LIMIT','count':ws.max_row});continue
   iterator=ws.iter_rows(values_only=True)
   grid=[]
   for _ in range(min(155,ws.max_row)):
    try:grid.append(next(iterator))
    except StopIteration:break
   candidates=header_candidates(grid)
   if not candidates:
    issues.append({'sheet':ws.title,'reason':'HEADER_NOT_RECOGNIZED','preview':[[str(v)[:45] if v is not None else '' for v in row[:10]] for row in grid[:8]]});continue
   score,start,height,mode,columns,ambiguous=candidates[0]
   if ambiguous:issues.append({'sheet':ws.title,'reason':'AMBIGUOUS_HEADER','details':ambiguous})
   if len(candidates)>1 and candidates[1][0]>=score-.2 and candidates[1][1]!=start:
    issues.append({'sheet':ws.title,'reason':'MULTIPLE_HEADER_CANDIDATES','selected_row':start+1,'other_row':candidates[1][1]+1})
   mapping,profiles,semantic_notes=semantic_columns(grid,start,height,columns)
   if schema_memory is not None:
    for field,(column,confidence,header) in columns.items():
     approved=schema_memory.lookup(header,source_type)
     if approved:
      if approved in mapping and mapping[approved]!=column:
       semantic_notes.append({'column':get_column_letter(column+1),'reason':'APPROVED_MAPPING_COLLISION','field':approved})
      else:
       if field!=approved and mapping.get(field)==column:mapping.pop(field,None)
       mapping[approved]=column

   if semantic_notes:issues.append({'sheet':ws.title,'reason':'SEMANTIC_REVIEW','details':semantic_notes})
   def read(values,k):
    i=mapping.get(k);return values[i] if i is not None and i<len(values) else None
   count=0;bad=Counter()
   # Read again to avoid losing rows during header scanning.
   for rn,values in enumerate(ws.iter_rows(values_only=True),1):
    if rn<=start+height:continue
    code=read(values,'material_no') or read(values,'code') or read(values,'name')
    supplier=read(values,'supplier')
    if code is None or supplier is None or not str(code).strip() or not str(supplier).strip():
     bad['MISSING_IDENTITY']+=1;continue
    base=dict(material_class=str(values[columns['name'][0]] or '') if 'name' in columns and mapping.get('name')!=columns['name'][0] and columns['name'][0]<len(values) else '',price_date=str(read(values,'date') or ''),code=str(code).strip(),supplier=str(supplier).strip(),name=str(read(values,'name') or '').strip(),material_no=str(read(values,'material_no') or '').strip(),alternate_code=str(read(values,'code') or '').strip(),source_fields={k:str(read(values,k) or '') for k in ('material_no','code','name','supplier')},semantic_review=bool(semantic_notes),year=None,month=None,quantity=None,price=None,currency=None,unit='PCS',source=filename,sheet=ws.title,status='REVIEW_REQUIRED')
    if mode=='VOLUME':
     year=year_of(read(values,'year'));month=month_of(read(values,'month'))
     if (year is None or month is None) and 'date' in mapping:year,month=date_parts(read(values,'date'))
     qty=amount(read(values,'qty'))
     if year is None or month is None or qty is None:
      bad['INVALID_PERIOD_OR_QUANTITY']+=1;continue
     base.update(kind='ACTUAL_MONTHLY',year=year,month=month,quantity=str(qty),cell=f'{get_column_letter(mapping["qty"]+1)}{rn}')
     rows.append(base);count+=1
    else:
     matches=[]
     for field,currency in [('eur','EUR'),('usd','USD'),('try','TRY')]:
      if field in mapping:
       p=amount(read(values,field))
       if p is not None and p>0:matches.append((field,currency,p))
     if not matches and 'price' in mapping:
      p=amount(read(values,'price'));raw=norm(read(values,'currency'))
      cur={'eur':'EUR','euro':'EUR','usd':'USD','try':'TRY','tl':'TRY'}.get(raw)
      if p is not None and p>0:matches.append(('price',cur,p))
     for field,currency,p in matches:
      record=dict(base,kind='PRICE',price=str(p),currency=currency,unit='PCS' if currency else None,cell=f'{get_column_letter(mapping[field]+1)}{rn}')
      rows.append(record);count+=1
     if not matches:bad['INVALID_OR_MISSING_PRICE']+=1
   issues.append({'sheet':ws.title,'reason':'DETECTION_SUMMARY','mode':mode,'header_row':start+1,'header_height':height,'confidence':round(sum(x[1] for x in columns.values())/len(columns),3),'columns':{k:get_column_letter(v+1) for k,v in mapping.items()},'extracted':count,'skipped':dict(bad)})
   if count==0:issues.append({'sheet':ws.title,'reason':'NO_VALID_DATA_ROWS'})
 finally:wb.close()
 return rows,issues

"""Bounded streaming Excel extraction with explicit provenance and review flags."""
from io import BytesIO
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from decimal import Decimal
from quote_parser import amount

def norm(v):return ' '.join(str(v or '').casefold().replace('ı','i').split())
ALIASES={'code':['malzeme kodu','material code','drawing nr','drawing number'], 'material_no':['malzeme no'], 'supplier':['firma','supplier'], 'name':['material name','description','malzeme sınıfı','malzeme sinifi'], 'year':['yıl','year'], 'month':['dönem','period'], 'qty':['net alım'], 'eau':['eau'], 'price':['unit price'], 'eur':['unit price €','unit price eur'], 'usd':['unit price $','unit price usd'], 'try':['unit price tl'], 'effect':['effect date'], 'tool':['tool cost']}
KEYS={norm(x):k for k,vals in ALIASES.items() for x in vals}
MONTHS=['ocak','şubat','mart','nisan','mayıs','haziran','temmuz','ağustos','eylül','ekim','kasım','aralık']

def extract_excel(blob,filename,max_rows=200000):
 wb=load_workbook(BytesIO(blob),read_only=True,data_only=True)
 rows=[];issues=[]
 try:
  for ws in wb:
   if ws.max_row>max_rows:
    issues.append(dict(sheet=ws.title,reason='ROW_LIMIT',count=ws.max_row));continue
   headers=None;mode=None;header_row=0
   for rn,values in enumerate(ws.iter_rows(values_only=True),1):
    if rn<=80:
     found={}
     for i,v in enumerate(values):
      k=KEYS.get(norm(v))
      if k and k not in found:found[k]=i
     if {'supplier','qty','year','month'}<=found.keys() and ('code' in found or 'material_no' in found or 'name' in found):headers=found;mode='VOLUME';header_row=rn;continue
     if {'code','supplier'}<=found.keys() and any(x in found for x in ('price','eur','usd','try','eau')):headers=found;mode='PRICE';header_row=rn;continue
    if not headers or rn<=header_row:continue
    def get(k):return values[headers[k]] if k in headers and headers[k]<len(values) else None
    code=str(get('code') or get('material_no') or get('name') or '').strip();supplier=str(get('supplier') or '').strip()
    if not code or not supplier:continue
    if mode=='VOLUME':
     qty=amount(get('qty'));year=get('year');month=get('month')
     try:y=int(year)
     except (TypeError,ValueError):continue
     m=MONTHS.index(norm(month))+1 if norm(month) in MONTHS else int(float(month)) if str(month).replace('.0','').isdigit() and 1<=int(float(month))<=12 else None
     if qty is None or m is None:continue
     rows.append(dict(code=code,supplier=supplier,name=str(get('name') or ''),kind='ACTUAL_MONTHLY',year=y,month=m,quantity=str(qty),price=None,currency=None,unit='PCS',source=filename,sheet=ws.title,cell=f'{get_column_letter(headers["qty"]+1)}{rn}',status='REVIEW_REQUIRED'))
    else:
     for key,currency in [('eur','EUR'),('usd','USD'),('try','TRY'),('price',None)]:
      price=amount(get(key))
      if price is None or price<=0:continue
      rows.append(dict(code=code,supplier=supplier,name=str(get('name') or ''),kind='PRICE',year=None,month=None,quantity=None,price=str(price),currency=currency,unit='PCS' if currency else None,source=filename,sheet=ws.title,cell=f'{get_column_letter(headers[key]+1)}{rn}',status='REVIEW_REQUIRED'))
   if not any(r['sheet']==ws.title for r in rows):issues.append(dict(sheet=ws.title,reason='NO_RECOGNIZED_ROWS'))
 finally:wb.close()
 return rows,issues

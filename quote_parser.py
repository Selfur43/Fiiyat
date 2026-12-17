"""Conservative Outlook quote candidates, including HTML tables and latest-message isolation."""
import io,re
from decimal import Decimal
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser

def amount(v):
 s=str(v or '').strip().replace(' ','')
 if ',' in s and '.' in s:s=s.replace('.','').replace(',','.') if s.rfind(',')>s.rfind('.') else s.replace(',','')
 else:s=s.replace(',','.')
 try:return Decimal(s)
 except Exception:return None

class Tables(HTMLParser):
 def __init__(self):super().__init__();self.tables=[];self.t=None;self.r=None;self.c=None
 def handle_starttag(self,tag,attrs):
  if tag=='table':self.t=[]
  elif tag=='tr' and self.t is not None:self.r=[]
  elif tag in ('td','th') and self.r is not None:self.c=[]
 def handle_data(self,data):
  if self.c is not None:self.c.append(data)
 def handle_endtag(self,tag):
  if tag in ('td','th') and self.c is not None:self.r.append(''.join(self.c).strip());self.c=None
  elif tag=='tr' and self.r is not None:self.t.append(self.r);self.r=None
  elif tag=='table' and self.t is not None:self.tables.append(self.t);self.t=None

CUT=re.compile(r'(?im)^\s*(?:From:|Gönderen:|-----Original Message-----|On .+ wrote:)')
PAT=re.compile(r'(?i)\b([A-Z0-9][A-Z0-9._-]{3,})\s+(?:numaral[ıi]\s+ürün\s+için\s+fiyat[ıi]m[ıi]z\s+|için\s+)([\d.,]+)\s*(EUR|EURO|USD|TRY|TL)\b')

def parse_content(text,html,sender,sent,source):
 quotes=[];issues=[]
 def trim(x):
  m=CUT.search(x or '');return x[:m.start()] if m else x or ''
 for i,line in enumerate(trim(text).splitlines(),1):
  hits=list(PAT.finditer(line))
  if len(hits)>1:issues.append(dict(location=f'line {i}',reason='MULTIPLE_PRICES'));continue
  if hits:
   m=hits[0];p=amount(m[2]);cur={'EURO':'EUR','TL':'TRY'}.get(m[3].upper(),m[3].upper())
   if p is not None and p>0:quotes.append(dict(code=m[1].upper(),supplier=sender,price=str(p),currency=cur,sent_at=sent,source=source,location=f'line {i}',status='REVIEW_REQUIRED'))
 parser=Tables();parser.feed(trim(html))
 for t,table in enumerate(parser.tables,1):
  if not table:continue
  headings=[''.join(c for c in h.lower() if c.isalnum()) for h in table[0]]
  def idx(*terms):return next((i for i,h in enumerate(headings) if any(term in h for term in terms)),None)
  ci=idx('materialcode','drawingnr','partnumber','malzemekodu');pi=idx('unitprice','price','fiyat');si=idx('supplier','firma','tedarikci');cu=idx('currency','parabirimi')
  if ci is None or pi is None:issues.append(dict(location=f'table {t}',reason='UNRECOGNIZED_TABLE'));continue
  for r,row in enumerate(table[1:],2):
   if max(ci,pi)>=len(row):continue
   code=row[ci].strip();raw=row[pi].strip();m=re.search(r'(?i)([\d.,]+)\s*(EUR|EURO|USD|TRY|TL)',raw)
   p=amount(m[1] if m else raw);cur=(row[cu].strip().upper() if cu is not None and cu<len(row) else m[2].upper() if m else '')
   cur={'EURO':'EUR','TL':'TRY'}.get(cur,cur)
   supplier=row[si].strip() if si is not None and si<len(row) else sender
   if code and p is not None and p>0 and cur in ('EUR','USD','TRY'):
    quotes.append(dict(code=code.upper(),supplier=supplier,price=str(p),currency=cur,sent_at=sent,source=source,location=f'table {t} row {r}',status='REVIEW_REQUIRED'))
   else:issues.append(dict(location=f'table {t} row {r}',reason='AMBIGUOUS_ROW'))
 unique={}
 for q in quotes:unique[(q['code'],q['supplier'],q['price'],q['currency'])]=q
 return list(unique.values()),issues

def parse_mail(blob,filename):
 if filename.lower().endswith('.msg'):
  import extract_msg
  m=extract_msg.openMsg(io.BytesIO(blob))
  try:
   sender=str(m.sender or '');sent=str(m.date or '');body=str(m.body or '');html=m.htmlBody or ''
   if isinstance(html,bytes):html=html.decode('utf-8',errors='replace')
  finally:m.close()
 elif filename.lower().endswith('.eml'):
  m=BytesParser(policy=policy.default).parsebytes(blob);sender=str(m.get('From',''));sent=str(m.get('Date',''))
  plain=m.get_body(preferencelist=('plain',));part=m.get_body(preferencelist=('html',))
  body=plain.get_content() if plain else '';html=part.get_content() if part else ''
 else:raise ValueError('Only .msg and .eml supported')
 return parse_content(body,html,sender,sent,filename)

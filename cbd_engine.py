"""CBD evidence candidate extraction. Never infer unconfirmed unit or currency."""
from io import BytesIO
from openpyxl import load_workbook
from quote_parser import amount

def extract_cbd(blob,filename):
 w=load_workbook(BytesIO(blob),read_only=True,data_only=True)
 try:
  if 'Piece Price' not in w.sheetnames:return [],[{'reason':'MISSING_PIECE_PRICE'}]
  ws=w['Piece Price'];labels={};issues=[]
  for row in ws.iter_rows(min_row=1,max_row=min(ws.max_row,110),max_col=min(ws.max_column,30)):
   for i,c in enumerate(row):
    val=''.join(ch for ch in str(c.value or '').lower() if ch.isalnum())
    for field,keys in {'code':['vibracousticpart','drawingnr'],'supplier':['suppliername'],'price':['totalcost'],'name':['partname'],'eau':['requestedvolumeyear']}.items():
     if any(k in val for k in keys) and field not in labels:
      following=[x for x in row[i+1:i+5] if x.value is not None]
      if len(following)==1:labels[field]=(following[0].value,following[0].coordinate)
  if not all(k in labels for k in ('code','supplier','price')):return [],[{'reason':'CBD_AMBIGUOUS_FIELDS','found':list(labels)}]
  price=amount(labels['price'][0])
  if price is None or price<=0:return [],[{'reason':'CBD_PRICE_NOT_NUMERIC'}]
  q=dict(code=str(labels['code'][0]),supplier=str(labels['supplier'][0]),price=str(price),currency='',sent_at='',source=filename,location='Piece Price!'+labels['price'][1],status='REVIEW_REQUIRED')
  issues.append({'reason':'CBD_CURRENCY_UNIT_AND_EFFECT_DATE_NEED_APPROVAL'})
  return [q],issues
 finally:w.close()

"""Excel importer. Source fields are kept distinct and ambiguous records flagged."""
import io,re
from datetime import date,datetime
from decimal import Decimal,InvalidOperation
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from semantic_mapper import map_headers,norm

def number(v):
    if v is None or isinstance(v,bool):return None
    if isinstance(v,(int,float,Decimal)):
        try:return Decimal(str(v))
        except InvalidOperation:return None
    s=str(v).strip().replace(' ','').replace('\u00a0','').replace('€','').replace('$','')
    if not re.fullmatch(r'[+-]?[0-9.,]+',s):return None
    if ',' in s and '.' in s:s=s.replace('.','').replace(',','.') if s.rfind(',')>s.rfind('.') else s.replace(',','')
    elif ',' in s:
        parts=s.split(',');s=s.replace(',','') if len(parts)==2 and len(parts[1])==3 else s.replace(',','.')
    elif '.' in s and s.count('.')>1:s=s.replace('.','')
    try:return Decimal(s)
    except InvalidOperation:return None

def year(v):
    if isinstance(v,(date,datetime)):return v.year
    try:
        n=int(v);return n if 2000<=n<=2100 else None
    except (ValueError,TypeError):return None

def month(v):
    if isinstance(v,(date,datetime)):return v.month
    months=['ocak','subat','mart','nisan','mayis','haziran','temmuz','agustos','eylul','ekim','kasim','aralik']
    s=norm(v)
    if s in months:return months.index(s)+1
    try:
        n=int(float(s));return n if str(float(s))==str(float(n)) and 1<=n<=12 else None
    except (ValueError,TypeError):return None

def txt(v):return str(v).strip() if v is not None else ''

def extract_excel(blob,filename,max_rows=500000):
    """Return (records, diagnostics). Compatible two-value return signature."""
    if hasattr(blob,'read'):blob=blob.read()
    wb=load_workbook(io.BytesIO(blob),read_only=True,data_only=True)
    records=[];issues=[]
    try:
        for ws in wb.worksheets:
            if ws.max_row and ws.max_row>max_rows:
                issues.append({'sheet':ws.title,'reason':'ROW_LIMIT'});continue
            header=None;header_row=0;mode=None;years={};count=0
            # Look for a true row-based header; pivot year columns are also supported.
            iterator=ws.iter_rows(values_only=True)
            for row_idx,values in enumerate(iterator,1):
                if header is None:
                    if row_idx>150:break
                    h=map_headers(values)
                    # When both Turkish fields coexist, Malzeme No is ID and text Malzeme Kodu is the name.
                    if any(norm(v)=='malzeme no' for v in values) and any(norm(v)=='malzeme kodu' for v in values):
                        idx=next(i for i,v in enumerate(values) if norm(v)=='malzeme kodu')
                        h['material_name']=idx
                    # Detect year columns independently of 'Yıl' label.
                    ys={i:year(v) for i,v in enumerate(values) if year(v) is not None}
                    ys={i:y for i,y in ys.items() if 2010<=y<=2100}
                    if ('material_no' in h or 'material_name' in h) and ('supplier' in h or 'price_eur' in h or 'price_usd' in h):
                        if 'quantity' in h and 'year' in h and 'month' in h: mode='VOLUME'
                        elif 'annual_volume' in h and 'description' in h: mode='SAMPLE'
                        elif ('price_eur' in h or 'price_usd' in h or 'price_try' in h or 'price' in h):mode='PRICE'
                        elif 'annual_volume' in h or 'description' in h:mode='SAMPLE'
                        elif ys or years:mode='PIVOT'
                        else:continue
                        header=h;header_row=row_idx;years=ys or years;continue
                    # Pivot may have year labels one row above material header.
                    if ys: years=ys
                    if ('material_no' in h or 'material_name' in h) and 'supplier' in h and years:
                        header=h;header_row=row_idx;mode='PIVOT';continue
                    continue
                def get(key):
                    idx=header.get(key);return values[idx] if idx is not None and idx<len(values) else None
                no=txt(get('material_no'));name=txt(get('material_name'))
                supplier=txt(get('supplier'));desc=txt(get('description'))
                if not (no or name):continue
                base={'material_no':no,'material_name':name,'description':desc,'sap_code':txt(get('sap_code')),
                      'material_class':txt(get('material_class')),'supplier':supplier,
                      'unit':txt(get('unit')),'source':filename,'sheet':ws.title,'origin':'Excel',
                      'effective_date':txt(get('effective_date')),'update_date':txt(get('update_date')),
                      'status':'REVIEW_REQUIRED' if not no or not name else 'SOURCE_EXTRACTED'}
                if mode=='VOLUME':
                    y=year(get('year'));m=month(get('month'));q=number(get('quantity'))
                    if y is None or m is None or q is None:continue
                    records.append({**base,'kind':'VOLUME','year':y,'month':m,'quantity':str(q),'location':f'{ws.title}!{get_column_letter(header["quantity"]+1)}{row_idx}' });count+=1
                elif mode=='PIVOT':
                    # Never fabricate monthly observations from annual pivot totals.
                    for idx,y in years.items():
                        q=number(values[idx] if idx<len(values) else None)
                        if q is None:continue
                        records.append({**base,'kind':'ANNUAL_ACTUAL','year':y,'quantity':str(q),'location':f'{ws.title}!{get_column_letter(idx+1)}{row_idx}','status':'PIVOT_ANNUAL_NO_MONTH_DETAIL'});count+=1
                elif mode=='PRICE':
                    for field,curr in [('price_eur','EUR'),('price_usd','USD'),('price_try','TRY'),('price',txt(get('currency')).upper())]:
                        if field not in header:continue
                        p=number(get(field))
                        if p is None or p<=0:continue
                        status=base['status'] if curr in ('EUR','USD','TRY') else 'REVIEW_CURRENCY'
                        records.append({**base,'kind':'PRICE','price':str(p),'currency':curr,'status':status,
                          'location':f'{ws.title}!{get_column_letter(header[field]+1)}{row_idx}' });count+=1
                elif mode=='SAMPLE':
                    raw_price=get('price_eur') or get('price')
                    sample_currency='EUR' if '€' in str(raw_price) else ('USD' if '$' in str(raw_price) else '')
                    records.append({**base,'kind':'SAMPLE','annual_volume':str(number(get('annual_volume')) or ''),
                        'price':str(number(raw_price) or ''),'currency':sample_currency,
                        'material_specification':txt(get('material_specification')),'price_term':txt(get('price_term')),
                        'location':f'{ws.title}!A{row_idx}'});count+=1
            if not count:issues.append({'sheet':ws.title,'reason':'NO_RECOGNIZED_ROWS','mode':mode or 'UNKNOWN'})
    finally:wb.close()
    return records,issues

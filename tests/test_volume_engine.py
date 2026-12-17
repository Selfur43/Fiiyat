from datetime import date
from volume_engine import annualize
from excel_engine import extract_excel
from openpyxl import Workbook
from io import BytesIO

def test_current_year_uses_calendar_months_not_observed_count():
 rows=[dict(kind='ACTUAL_MONTHLY',year=2026,month=m,code='A',supplier='S',quantity='10') for m in (1,2,3,4,5)]
 x=annualize(rows,date(2026,12,17))[0]
 assert x['actual']==50 and abs(float(x['annual'])-50*12/11)<1e-9
 assert x['coverage']=='REVIEW_MISSING_MONTHS'
 assert x['denominator']==11

def test_historical_year_is_not_annualized():
 rows=[dict(kind='ACTUAL_MONTHLY',year=2025,month=1,code='A',supplier='S',quantity='50')]
 assert annualize(rows,date(2026,12,17))[0]['annual']==50

def test_sayfa1_turkish_headers():
 wb=Workbook();ws=wb.active;ws.title='Sayfa1'
 ws.append(['Malzeme No','Malzeme Kodu','Malzeme Sınıfı','Firma','Net Alım','Dönem','Yıl'])
 ws.append(['100','ABC','Parça','Tedarikçi',12,'Ocak',2026])
 out=BytesIO();wb.save(out)
 rows,issues=extract_excel(out.getvalue(),'Ağustos2026_Aylara Göre Satınalma Dağılımı.xlsx')
 assert len(rows)==1,(rows,issues)
 assert rows[0]['year']==2026 and rows[0]['month']==1 and rows[0]['quantity']=='12'

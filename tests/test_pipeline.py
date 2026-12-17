from io import BytesIO
from openpyxl import Workbook
from excel_engine import extract_excel
from analytics_engine import compare,annual_volumes

def test_excel_to_analytics():
 w=Workbook();s=w.active;s.append(['Malzeme Kodu','Firma','Net Alım','Dönem','Yıl']);s.append(['M1','A',100,'Ocak',2026]);b=BytesIO();w.save(b)
 rows,issues=extract_excel(b.getvalue(),'monthly.xlsx')
 assert len(rows)==1 and annual_volumes(rows,2026)[0]['actual']==100
 assert compare('15','12.5','25000')['potential_saving']==62500

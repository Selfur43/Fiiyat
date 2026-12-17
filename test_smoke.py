import io
from openpyxl import Workbook
from excel_engine import extract_excel
from fx_engine import to_eur

def run(lines):
 w=Workbook();s=w.active
 for row in lines:s.append(row)
 b=io.BytesIO();w.save(b)
 return extract_excel(b.getvalue(),'test.xlsx')
price,issues=run([['Material Code','Material Name','Supplier','Birim','SAP Code','Unit Price €','Unit Price $','Update Date','Effect Date'],['150.3.01.006.057','M12X160 CIVATA (ISO 4014)','Afb Group Otomotiv A.Ş. (EUR)','ADET','320.01.2721','0,5500 €',None,'21.11.2023','31.12.2023']])
print('price',price,issues)
assert price[0]['material_no']=='150.3.01.006.057' and price[0]['material_name']=='M12X160 CIVATA (ISO 4014)' and price[0]['sap_code']=='320.01.2721'
vol,issues=run([['Malzeme No','Malzeme Kodu','Firma','Malzeme Sınıfı','Net Alım','Dönem','Yıl'],['150.3.01.006.057','M12X160 CIVATA','ABC','Parça',120,'Kasım',2026]])
print('volume',vol,issues)
assert len(vol)==1 and vol[0]['kind']=='VOLUME'
pivot,issues=run([['Toplam Net Alım',None,None,None,2015,2016,2026],['Malzeme No','Malzeme Kodu','Firma','Malzeme Sınıfı',None,None,None],['123','Civata','ABC','Parça',10,20,30]])
print('pivot',pivot,issues)
assert len(pivot)==3
sample,issues=run([['DATE','DRAWING NR','DESCRIPTION','EAU','SUPPLIER','MATERIAL','UNIT PRICE'],['6.01.2026','RD200_H138_1560g','Plastic Piston',25000,'PLASKAL','PA6.6',9.705]])
print('sample',sample,issues)
assert sample and sample[0]['material_name']=='RD200_H138_1560g'
assert to_eur('10','USD','0.9')==9
print('ALL PASS')

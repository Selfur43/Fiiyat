from quote_parser import parse_content
from storage import connect,add_master,resolve,save_quotes

def test_html_multiple_quotes():
 html='<table><tr><th>Material Code</th><th>Supplier</th><th>Unit Price</th></tr><tr><td>MAT1001</td><td>ABC</td><td>12,50 EUR</td></tr><tr><td>MAT1002</td><td>ABC</td><td>13,20 EUR</td></tr></table>'
 rows,issues=parse_content('',html,'ABC','2026-12-17','x.msg')
 assert len(rows)==2

def test_old_thread_is_ignored():
 rows,_=parse_content('MAT1001 için 12,50 EUR\nFrom: older\nMAT1001 için 15,00 EUR','','ABC','2026-12-17','x.msg')
 assert len(rows)==1 and rows[0]['price']=='12.50'

def test_master_and_dedup(tmp_path):
 c=connect(str(tmp_path/'x.sqlite3'));add_master(c,'material','MAT1001','PART1');assert resolve(c,'material','MAT1001')=='PART1'
 q=[dict(code='MAT1001',supplier='ABC',price='12.5',currency='EUR',sent_at='2026-12-17',location='line 1')]
 assert save_quotes(c,'x.msg',b'a',q) and not save_quotes(c,'x.msg',b'a',q)

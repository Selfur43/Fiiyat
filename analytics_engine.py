from decimal import Decimal
from collections import defaultdict
from quote_parser import amount

def compare(current_price,new_price,annual_volume):
 old=amount(current_price);new=amount(new_price);qty=amount(annual_volume)
 if any(x is None or x<=0 for x in (old,new,qty)):raise ValueError('Positive verified EUR/PCS and annual volume required')
 return dict(current_cost=old*qty,alternative_cost=new*qty,unit_difference=old-new,price_difference_pct=(old-new)/old*100,potential_saving=(old-new)*qty)

def annual_volumes(rows,year,completed_months=None):
 groups=defaultdict(lambda:{'sum':Decimal(0),'months':set()})
 for r in rows:
  if r['kind']!='ACTUAL_MONTHLY' or r['year']!=year:continue
  k=(r['code'],r['supplier']);groups[k]['sum']+=amount(r['quantity']);groups[k]['months'].add(r['month'])
 out=[]
 for (code,supplier),v in groups.items():
  status='HISTORICAL_ACTUAL';qty=v['sum']
  if completed_months is not None:
   if completed_months<1:status='REVIEW_NO_COMPLETED_MONTHS'
   elif v['months']!=set(range(1,completed_months+1)):status='REVIEW_MISSING_MONTHS'
   else:qty=qty*12/Decimal(completed_months);status='PROJECTED'
  out.append(dict(code=code,supplier=supplier,annual_quantity=qty,actual=v['sum'],status=status,months=len(v['months'])))
 return out

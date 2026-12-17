"""Calendar-based annualization; missing transaction months are not necessarily missing data."""
from collections import defaultdict
from datetime import date
from decimal import Decimal,InvalidOperation

def annualize(rows,today=None):
 today=today or date.today();closed=today.month-1
 groups=defaultdict(lambda:{'total':Decimal(0),'months':set()})
 for r in rows:
  if r.get('kind')!='ACTUAL_MONTHLY':continue
  try:
   y=int(r['year']);m=int(r['month']);q=Decimal(str(r['quantity']))
   if not q.is_finite() or m not in range(1,13) or y>today.year or (y==today.year and m>closed):continue
  except (ValueError,TypeError,InvalidOperation,KeyError):continue
  key=(y,str(r.get('code') or ''),str(r.get('supplier') or ''))
  groups[key]['total']+=q;groups[key]['months'].add(m)
 out=[]
 for (y,code,supplier),g in groups.items():
  current=y==today.year
  annual=g['total']*12/closed if current and closed else g['total']
  expected=set(range(1,closed+1)) if current else set(range(1,13))
  absent=sorted(expected-g['months'])
  out.append(dict(year=y,code=code,supplier=supplier,actual=g['total'],annual=annual,
    denominator=closed if current else 12,months=len(g['months']),missing_months=','.join(map(str,absent)),
    status='CURRENT_YEAR_PROJECTION' if current and closed else 'HISTORICAL_ACTUAL' if not current else 'NO_CLOSED_MONTH',
    coverage='MONTHS_WITHOUT_TRANSACTIONS_OR_DATA_UNKNOWN' if absent else 'ALL_MONTHS_REPRESENTED'))
 return sorted(out,key=lambda x:(-x['year'],x['code'],x['supplier']))

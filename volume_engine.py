"""Current-year YTD annualisation with transparent missing-month flags."""
from collections import defaultdict
from decimal import Decimal
from datetime import date
from quote_parser import amount

def annualize(rows, today=None):
    today=today or date.today()
    cutoff=today.month-1
    groups=defaultdict(lambda:{'total':Decimal(0),'months':set(),'rows':0})
    for r in rows:
        if r.get('kind')!='ACTUAL_MONTHLY':continue
        try:
            year=int(r['year']);month=int(r['month']);qty=amount(r['quantity'])
        except (ValueError,TypeError,KeyError):continue
        if qty is None or month not in range(1,13) or year>today.year:continue
        if year==today.year and month>cutoff:continue
        key=(year,str(r.get('code') or ''),str(r.get('supplier') or ''))
        g=groups[key];g['total']+=qty;g['months'].add(month);g['rows']+=1
    result=[]
    for (year,code,supplier),g in groups.items():
        current=year==today.year
        projected=(g['total']*Decimal(12)/Decimal(cutoff)) if current and cutoff>0 else g['total']
        expected=set(range(1,cutoff+1)) if current else set(range(1,13))
        missing=sorted(expected-g['months'])
        result.append(dict(year=year,code=code,supplier=supplier,actual=g['total'],annual=projected,
            denominator=cutoff if current else 12,months=len(g['months']),missing_months=','.join(map(str,missing)),
            status=('CURRENT_YEAR_PROJECTION' if current and cutoff>0 else 'CURRENT_YEAR_NO_CLOSED_MONTH' if current else 'HISTORICAL_ACTUAL'),
            coverage=('REVIEW_MISSING_MONTHS' if missing else 'COMPLETE_PERIOD')))
    return sorted(result,key=lambda x:(-x['year'],x['code'],x['supplier']))

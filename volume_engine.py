"""Current-year annualization by elapsed completed calendar months."""
from collections import defaultdict
from datetime import date
from decimal import Decimal

def annualize(rows,current_year=None,completed_months=None):
    today=date.today(); current_year=current_year or today.year
    if completed_months is None: completed_months=today.month-1
    if not 0<=completed_months<=12: raise ValueError('completed_months must be 0..12')
    groups=defaultdict(lambda:{'actual':Decimal('0'),'months':set(),'name':''})
    for r in rows:
        if r.get('kind')!='VOLUME': continue
        try: year=int(r.get('year')); month=int(r.get('month')); qty=Decimal(str(r.get('quantity')))
        except (ValueError,TypeError): continue
        if not 1<=month<=12: continue
        key=(year,r.get('material_no') or '',r.get('supplier') or '')
        g=groups[key];g['actual']+=qty;g['months'].add(month)
        g['name']=g['name'] or r.get('material_name') or ''
    result=[]
    for (year,number,supplier),g in groups.items():
        denom=completed_months if year==current_year else 12
        annual=(g['actual']*Decimal(12)/Decimal(denom)) if year==current_year and denom else (None if year==current_year else g['actual'])
        result.append({'year':year,'material_no':number,'material_name':g['name'],'supplier':supplier,'actual':float(g['actual']),'annual':float(annual) if annual is not None else None,'months_observed':len(g['months']),'missing_months':','.join(map(str,sorted(set(range(1,denom+1))-g['months']))),'status':'CURRENT_YEAR_PROJECTION' if year==current_year else 'HISTORICAL_ACTUAL'})
    return result

"""Auditable header suggestions. No LLM, no implicit approval."""
from difflib import SequenceMatcher
from excel_engine import FIELDS, norm, value_role

EXTRA = {
 'material_no':['factory number','internal material reference','fabrika numarasi','sap number','internal item number'],
 'code':['item reference','article ref','drawing reference','supplier part reference'],
 'name':['product description','item text','part description','urun tanimi','malzeme tanimi'],
 'supplier':['source vendor','satici','tedarik eden firma','supplier company'],
 'qty':['net purchased units','total purchased quantity','received quantity','alim adedi'],
 'price':['quotation rate','piece cost','unit quotation','offered unit price'],
 'date':['quotation date','document timestamp','effective date'],
 'month':['accounting month','fiscal period'],
 'year':['calendar year','fiscal year'],
}

def suggest_column(header, values=(), memory=None, source_type=''):
    """Return ranked hypotheses, not a forced mapping.

    memory: optional SchemaMemory object. Explicit user approvals outrank guesses.
    """
    if memory:
        approved=memory.lookup(header,source_type)
        if approved:
            return {'field':approved,'confidence':1.0,'status':'APPROVED_MEMORY',
                    'candidates':[{'field':approved,'score':1.0}]}
    label=norm(header)
    sample=[v for v in values if v is not None and str(v).strip()][:100]
    kinds={k:sum(value_role(v)==k for v in sample)/len(sample) for k in
           ('factory_id','part_id','description','number','date','year','month')} if sample else {}
    candidates=[]
    for field,aliases in FIELDS.items():
        terms=[norm(x) for x in aliases+EXTRA.get(field,[])]
        score=max((1.0 if label==x else .88 if x and len(x)>4 and x in label else
                   .75*SequenceMatcher(None,label,x).ratio()) for x in terms)
        if field=='material_no':score+=.12*kinds.get('factory_id',0)
        if field=='code':score+=.12*kinds.get('part_id',0)-.22*kinds.get('description',0)
        if field=='name':score+=.15*kinds.get('description',0)
        if field in ('price','qty'):score-=.35*kinds.get('factory_id',0)
        if field=='year':score+=.1*kinds.get('year',0)
        if field=='month':score+=.1*kinds.get('month',0)
        candidates.append({'field':field,'score':round(min(1,max(0,score)),3)})
    candidates.sort(key=lambda x:x['score'],reverse=True)
    top=candidates[0]
    margin=top['score']-candidates[1]['score']
    status='SUGGESTED' if top['score']>=.82 and margin>=.10 else 'REVIEW_REQUIRED'
    return {'field':top['field'] if status=='SUGGESTED' else None,
            'confidence':top['score'],'status':status,'candidates':candidates[:4]}


def suggest_schema(headers, rows, memory=None, source_type=''):
    """Produce one suggestion per physical column; preserve duplicates for review."""
    result=[]
    for i,h in enumerate(headers):
        values=[r[i] for r in rows if i<len(r)]
        result.append({'column_index':i,'header':str(h or ''),
                       **suggest_column(h,values,memory,source_type)})
    selected=[x['field'] for x in result if x['field']]
    for item in result:
        if item['field'] and selected.count(item['field'])>1:
            item['status']='REVIEW_REQUIRED_DUPLICATE';item['field']=None
    return result

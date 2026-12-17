"""Conservative matching of normalized Excel, CBD and MSG candidate records."""
from collections import defaultdict
from decimal import Decimal,InvalidOperation
from difflib import SequenceMatcher
import re
import unicodedata

def normalize(value):
    s=str(value or '').casefold().replace('ı','i')
    s=''.join(c for c in unicodedata.normalize('NFKD',s) if not unicodedata.combining(c))
    return ' '.join(re.findall(r'[a-z0-9]+',s))

def identifiers(row):
    return {normalize(row.get(k)) for k in ('material_no','alternate_code','code','drawing_number')
            if row.get(k) and normalize(row.get(k))}

def compare_records(left,right):
    """Same ID and supplier => candidate. Similar descriptions alone never match."""
    ids=identifiers(left)&identifiers(right)
    a=normalize(left.get('supplier'));b=normalize(right.get('supplier'))
    if not ids:
        return {'status':'REVIEW_REQUIRED','reason':'NO_SHARED_VERIFIED_IDENTIFIER','score':0}
    if not a or not b:
        return {'status':'REVIEW_REQUIRED','reason':'SUPPLIER_MISSING','score':.65}
    if a!=b:
        return {'status':'REVIEW_REQUIRED','reason':'SUPPLIER_DIFFERENT_OR_ALIAS_UNVERIFIED','score':.65}
    n1=normalize(left.get('name'));n2=normalize(right.get('name'))
    if n1 and n2 and SequenceMatcher(None,n1,n2).ratio()<.35:
        return {'status':'REVIEW_REQUIRED','reason':'DESCRIPTION_CONFLICT','score':.7}
    return {'status':'MATCH_CANDIDATE','reason':'SHARED_IDENTIFIER_AND_SUPPLIER','score':.95,
            'shared_ids':sorted(ids)}

def check_price_comparability(old,new):
    for field in ('currency','unit'):
        a=normalize(old.get(field));b=normalize(new.get(field))
        if not a or not b or a!=b:
            return {'comparable':False,'reason':f'{field.upper()}_MISSING_OR_DIFFERENT'}
    try:
        a=Decimal(str(old['price']));b=Decimal(str(new['price']))
        if not a.is_finite() or not b.is_finite() or a<=0 or b<=0:raise InvalidOperation
    except (KeyError,TypeError,ValueError,InvalidOperation):
        return {'comparable':False,'reason':'INVALID_PRICE'}
    return {'comparable':True,'difference':str(a-b),'currency':old['currency'],
            'unit':old['unit']}

def validate_sources(records):
    """Return possible cross-source links; never auto-approve or overwrite records."""
    results=[]
    for i,left in enumerate(records):
        for j in range(i+1,len(records)):
            right=records[j]
            if left.get('source')==right.get('source'):continue
            if not identifiers(left)&identifiers(right):continue
            decision=compare_records(left,right)
            results.append({'left_index':i,'right_index':j,**decision})
    return results

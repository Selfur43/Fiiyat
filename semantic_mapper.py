"""Conservative column mapping. Material No/Code and Material Name/Drawing No are project aliases."""
import re, unicodedata

def norm(v):
    s=unicodedata.normalize('NFKD',str(v or '').replace('ı','i').replace('İ','I'))
    return re.sub(r'[^a-z0-9]+',' ',''.join(c for c in s.lower() if not unicodedata.combining(c))).strip()

ALIASES={
 'material_no':['material no','material code','malzeme no','malzeme kodu','part number','part no'],
 'material_name':['material name','drawing nr','drawing no','drawing number','urun adi','urun ismi'],
 'description':['description','urun aciklamasi','malzeme aciklamasi'],
 'sap_code':['sap code','sap no','sap number'],
 'material_class':['malzeme sinifi','material class'],
 'supplier':['firma','supplier','supplier name','vendor','tedarikci'],
 'quantity':['net alim','toplam net alim','purchase quantity','net purchase','quantity','qty'],
 'year':['yil','year'], 'month':['donem','month','period'],
 'price_eur':['unit price','unit price eur','unit price euro','birim fiyat eur','price eur'],
 'price_usd':['unit price usd','unit price dollar','unit price $','price usd'],
 'price_try':['unit price tl','unit price try','price tl','price try'],
 'price':['price','birim fiyat','quoted price'], 'currency':['currency','para birimi'],
 'effective_date':['effect date','effective date','valid from'],
 'update_date':['update date','record date'], 'record_date':['date','tarih'],
 'annual_volume':['eau','annual volume','annual quantity'],
 'unit':['birim','unit','uom'], 'tooling_cost':['tool cost','tooling cost'],
 'material_specification':['material'], 'price_term':['mpb term'],
}
LOOKUP={norm(alias):field for field,aliases in ALIASES.items() for alias in aliases}

def map_headers(values):
    result={}
    for i,value in enumerate(values):
        raw=str(value or '').lower()
        key=('price_eur' if ('unit price' in raw and '€' in raw) else 'price_usd' if ('unit price' in raw and '$' in raw) else LOOKUP.get(norm(value)))
        if key and key not in result: result[key]=i
    return result

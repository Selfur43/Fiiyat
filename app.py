"""Purchasing Intelligence: traceable, product-first review workflow."""
import os
from pathlib import Path
from decimal import Decimal
import pandas as pd
import streamlit as st
from storage import connect,ensure_business,save_base,save_quotes
from excel_engine import extract_excel
from quote_parser import parse_mail
from cbd_engine import extract_cbd
from volume_engine import annualize
from fx_engine import convert
from cross_source_validator import normalize

st.set_page_config(page_title='Purchasing Intelligence',layout='wide')
st.title('Purchasing Intelligence | Satın Alma Analiz Merkezi')
st.caption('Kaynak yükle → Malzeme No / Malzeme Adı seç → Teklifleri incele → Karşılaştır → Dashboard')
DB=os.getenv('PURCHASING_DB','/tmp/purchasing_unified.sqlite3')
Path(DB).parent.mkdir(parents=True,exist_ok=True)
c=connect(DB);ensure_business(c)

def sql(query,params=()):return pd.read_sql_query(query,c,params=params)
def show(df):st.dataframe(df.head(1500),width='stretch',hide_index=True)
def nonempty(x):return pd.notna(x) and str(x).strip() not in ('','None','nan')
def records():
 b=sql('''SELECT b.id,b.code,COALESCE(NULLIF(e.material_no,''),b.code) AS material_no,
 COALESCE(NULLIF(e.material_name,''),NULLIF(b.name,''),'') AS material_name,
 COALESCE(e.material_class,'') AS material_class,b.supplier,b.price,b.currency,b.quantity,b.year,b.month,b.kind,b.source,
 b.sheet||'!'||b.cell AS location,COALESCE(e.price_date,'') AS date,b.status,'Excel' AS origin,
 COALESCE(b.unit,'') AS unit FROM base_rows b LEFT JOIN row_extras e ON e.base_id=b.id''')
 q=sql('''SELECT q.id,q.code AS material_no,q.code,'' AS material_name,'' AS material_class,q.supplier,
 q.price,q.currency,NULL AS quantity,NULL AS year,NULL AS month,'QUOTE' AS kind,
 COALESCE(i.filename,'') AS source,q.location,q.sent_at AS date,q.status,'MSG/CBD' AS origin,'PCS' AS unit
 FROM quotes q LEFT JOIN imports i ON i.hash=q.hash''')
 b['record_id']='E'+b.id.astype(str);q['record_id']='Q'+q.id.astype(str)
 df=pd.concat([b,q],ignore_index=True)
 aliases=dict(c.execute('SELECT alias,canonical FROM supplier_aliases').fetchall())
 df['supplier_clean']=df.supplier.fillna('').astype(str).str.replace(r'\s*\((?:EUR|USD|TRY)\)\s*$','',regex=True).str.strip()
 df['supplier_clean']=df.supplier_clean.map(lambda x:aliases.get(normalize(x),x))
 df['material_no']=df.material_no.fillna('').astype(str)
 df['material_name']=df.material_name.fillna('').astype(str)
 return df

def select_product(df,prefix):
 codes=sorted(x for x in df.material_no.unique() if x.strip())
 a,b=st.columns(2)
 with a:code=st.selectbox('Malzeme No', ['Seçiniz']+codes,key=prefix+'no')
 if code=='Seçiniz':return df.iloc[:0],None
 df=df[df.material_no==code].copy()
 names=sorted(x for x in df.material_name.unique() if x.strip())
 with b:name=st.selectbox('Malzeme Adı / açıklaması',['Tümü']+names,key=prefix+'name')
 if name!='Tümü':df=df[df.material_name==name]
 return df,code

page=st.sidebar.radio('Sayfa',['📥 Kaynakları Yükle','🔎 Ürün ve Tedarikçi Seç','✉️ Yeni MSG / CBD','💶 Fiyat Karşılaştır','📊 Dashboard'])
if page.startswith('📥'):
 st.subheader('Excel kaynaklarını kaydet')
 st.info('Dosyalar sırayla işlenir. İçe aktarılan veriler mevcut veritabanına eklenir; eski kayıtlar silinmez.')
 files=st.file_uploader('Excel dosyaları',type=['xlsx','xlsm'],accept_multiple_files=True)
 if st.button('Seçili dosyaları sırayla kaydet',disabled=not files):
  for f in files:
   try:
    data=f.getvalue();rows,issues=extract_excel(data,f.name)
    if not rows:st.warning(f'{f.name}: Kayıt bulunamadı. {issues[:3]}');continue
    added=save_base(c,f.name,data,rows)
    st.success(f'{f.name}: {len(rows)} kayıt; '+('kaydedildi' if added else 'önceden yüklenmiş'))
    with st.expander('Kaynak kontrol raporu'):st.json(issues[:30])
   except Exception as exc:st.error(f'{f.name}: {type(exc).__name__}: {exc}')
 show(sql('SELECT filename,count FROM base_imports ORDER BY filename'))
elif page.startswith('🔎'):
 st.subheader('Malzeme No, Malzeme Adı ve tedarikçi kataloğu')
 df=records();selected,code=select_product(df,'catalog')
 if code:
  suppliers=sorted(selected.supplier_clean.dropna().unique())
  supplier=st.selectbox('Tedarikçi',['Tümü']+suppliers)
  if supplier!='Tümü':selected=selected[selected.supplier_clean==supplier]
  term=st.text_input('Kaynak / açıklama içinde ara')
  if term:selected=selected[selected.astype(str).apply(lambda col:col.str.contains(term,case=False,regex=False)).any(axis=1)]
  show(selected[['material_no','material_name','material_class','supplier_clean','price','currency','quantity','year','month','kind','date','source','location','status']])
  missing=selected[selected.material_name.str.strip()=='']
  if len(missing):st.warning(f'{len(missing)} kayıtta Malzeme Adı bulunmuyor. Bu bilgi uydurulmadı.')
 st.markdown('#### Tedarikçi adı doğrulama')
 with st.form('alias'):
  raw=st.selectbox('Kaynak tedarikçi adı',['']+sorted(x for x in df.supplier_clean.dropna().unique() if x))
  canonical=st.text_input('Doğrulanmış tedarikçi adı',value=raw)
  if st.form_submit_button('Bu ad eşleştirmesini kaydet') and raw.strip() and canonical.strip():
   with c:c.execute('INSERT OR REPLACE INTO supplier_aliases VALUES(?,?)',(normalize(raw),canonical.strip()))
   st.success('Kaydedildi')
elif page.startswith('✉️'):
 st.subheader('Yeni MSG / EML / CBD teklif adayları')
 uploads=st.file_uploader('Dosyaları seç',type=['msg','eml','xlsx'],accept_multiple_files=True)
 if st.button('Dosyaları sırayla işle',disabled=not uploads):
  for f in uploads:
   try:
    data=f.getvalue()
    quotes=extract_cbd(data,f.name) if f.name.lower().endswith('.xlsx') else parse_mail(data,f.name)
    st.write(f.name,len(quotes),'aday')
    if quotes:save_quotes(c,f.name,data,quotes)
    else:st.warning('Teklif bulunamadı; e-postada fiyat yok anlamına gelmez.')
   except Exception as exc:st.error(f'{f.name}: {exc}')
 show(sql('SELECT q.id,i.filename,q.code,q.supplier,q.price,q.currency,q.sent_at,q.location,q.status FROM quotes q LEFT JOIN imports i ON i.hash=q.hash ORDER BY q.id DESC LIMIT 500'))
elif page.startswith('💶'):
 st.subheader('Ürün bazlı fiyat karşılaştırması')
 df=records();selected,code=select_product(df,'compare')
 if code:
  suppliers=sorted(selected.supplier_clean.dropna().unique())
  chosen=st.multiselect('Karşılaştırılacak tedarikçiler',suppliers,default=[])
  if chosen:selected=selected[selected.supplier_clean.isin(chosen)]
  prices=selected[selected.price.notna() & (selected.price.astype(str).str.strip()!='')].copy()
  show(prices[['record_id','material_no','material_name','supplier_clean','price','currency','unit','date','year','quantity','source','location','status']])
  if len(prices)>1:
   st.warning('Fiyatlar yalnızca aynı ürün, aynı ölçü birimi ve doğrulanmış dönem için karşılaştırılmalıdır. Eski kayıtlar otomatik güncel kabul edilmez.')
   labels={r.record_id:f'{r.record_id} | {r.supplier_clean} | {r.price} {r.currency} | {r.source}' for r in prices.itertuples()}
   ids=list(labels)
   old_id=st.selectbox('Mevcut fiyat kaydı',ids,format_func=lambda x:labels[x])
   new_id=st.selectbox('Yeni teklif kaydı',ids,index=min(1,len(ids)-1),format_func=lambda x:labels[x])
   old=prices[prices.record_id==old_id].iloc[0];new=prices[prices.record_id==new_id].iloc[0]
   st.markdown('#### Döviz dönüşümü')
   rate_date=st.date_input('Kur tarihi')
   fx=st.number_input('1 USD kaç EUR? (doğrulanmış kur)',min_value=0.000001,value=0.90,format='%.6f')
   st.caption('0,90 yalnızca düzenlenebilir örnek başlangıç değeridir, gerçek kur değildir.')
   volumes=annualize(df[(df.kind=='ACTUAL_MONTHLY')&(df.material_no==code)].to_dict('records'))
   if volumes:show(pd.DataFrame(volumes)[['year','code','supplier','actual','annual','months','coverage']])
   annual=st.number_input('Doğrulanmış yıllık hacim (adet)',min_value=0.0,value=0.0,step=1.0)
   confirm=st.checkbox('Ürün eşleşmesini, fiyat birimini, kur tarihini ve yıllık hacmi kontrol ettim')
   if st.button('Karşılaştırmayı hesapla'):
    if old_id==new_id:st.error('İki farklı fiyat kaydı seçilmeli')
    elif not confirm:st.error('Önce doğrulama kutusunu işaretleyin')
    elif not old.unit or not new.unit or old.unit!=new.unit:st.error('Ölçü birimi eksik veya farklı')
    elif not old.material_name or not new.material_name or normalize(old.material_name)!=normalize(new.material_name):st.error('Malzeme adı eşleşmesi doğrulanmadı')
    elif annual<=0:st.error('Yıllık hacim gerekli')
    else:
     try:
      old_eur=convert(old.price,old.currency,'EUR',fx,rate_date.isoformat())
      new_eur=convert(new.price,new.currency,'EUR',fx,rate_date.isoformat())
      delta=old_eur-new_eur
      st.metric('Birim fiyat farkı',f'{delta:.4f} EUR/{old.unit}')
      st.metric('Potansiyel yıllık tasarruf',f'{delta*Decimal(str(annual)):,.2f} EUR')
      st.caption('Bu bir senaryodur; teklif geçerliliği ve fiyat tarihi ayrıca doğrulanmalıdır.')
     except Exception as exc:st.error(str(exc))
else:
 st.subheader('Dashboard ve veri kalitesi')
 df=records()
 a,b,d=st.columns(3)
 a.metric('Kayıt',len(df));b.metric('Malzeme No',df.material_no.replace('',pd.NA).nunique());d.metric('Tedarikçi',df.supplier_clean.replace('',pd.NA).nunique())
 if len(df):
  st.bar_chart(df.groupby('kind').size())
  st.markdown('#### Eksik malzeme adı ve fiyat tarihi')
  st.metric('Malzeme adı eksik',int((df.material_name.str.strip()=='').sum()))
  st.metric('Fiyat tarihi eksik',int(((df.kind.isin(['PRICE','QUOTE']))&(df.date.fillna('').astype(str).str.strip()=='')).sum()))
  vol=pd.DataFrame(annualize(df[df.kind=='ACTUAL_MONTHLY'].to_dict('records')))
  if len(vol):
   year=st.selectbox('Yıl',sorted(vol.year.unique(),reverse=True))
   view=vol[vol.year==year]
   st.caption('İşlem bulunmayan aylar veri eksikliği olarak kesin sınıflandırılmaz.')
   show(view)
   st.bar_chart(view.head(30).set_index('code')['annual'].astype(float))

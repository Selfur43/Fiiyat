"""Purchasing Intelligence: choose actual imported records, not canonical IDs."""
import os, time
from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px
from storage import connect, ensure_business, save_base, save_quotes
from excel_engine import extract_excel
from quote_parser import parse_mail, amount
from cbd_engine import extract_cbd
from analytics_engine import compare
from volume_engine import annualize
from datetime import date

st.set_page_config(page_title='Purchasing Intelligence', page_icon='📊', layout='wide')
st.markdown('''<style>
.block-container{padding-top:1.6rem;max-width:1450px}
h1{letter-spacing:-.035em;color:#163456}h2,h3{color:#234b6b}
div[data-testid="stMetric"]{background:linear-gradient(120deg,#edf5ff,#f6fbff);border:1px solid #dbe8f5;padding:15px;border-radius:15px}
div[data-testid="stButton"] button[kind="primary"]{background:#146c8a;border-radius:9px}
</style>''',unsafe_allow_html=True)
st.title('Purchasing Intelligence | Fiyat Karşılaştırma Merkezi')
st.caption('Kaynakları bir kez yükle  •  Ürün ve tedarikçiyi seç  •  Teklifleri karşılaştır  •  Dashboard')
DB=os.getenv('PURCHASING_DB','/tmp/purchasing_unified.sqlite3')
Path(DB).parent.mkdir(parents=True,exist_ok=True)
c=connect(DB);ensure_business(c)
def sql(q,p=()):return pd.read_sql_query(q,c,params=p)
def display(df):st.dataframe(df.head(1000),use_container_width=True,hide_index=True)
def nonempty(x):return str(x or '').strip() not in ('','None','nan')
def records():
 b=sql('SELECT id,code,name,supplier,price,currency,quantity,year,month,kind,source,sheet,cell,status FROM base_rows')
 q=sql('SELECT id,code,supplier,price,currency,sent_at,location,status,hash FROM quotes')
 if len(b):b['origin']='Excel';b['record_id']='E'+b.id.astype(str);b['date']='';b['location']=b.sheet.fillna('')+'!'+b.cell.fillna('')
 if len(q):
  q['origin']='MSG/CBD';q['record_id']='Q'+q.id.astype(str);q['name']='';q['quantity']=None;q['year']=None;q['month']=None;q['kind']='QUOTE';q['date']=q.sent_at;q['source']=q['hash'].map(dict(c.execute('SELECT hash,filename FROM imports').fetchall()));q['source']=q['source'].fillna('')
 columns=['record_id','code','name','supplier','price','currency','quantity','year','month','kind','source','location','date','origin','status']
 return pd.concat([b,q],ignore_index=True).reindex(columns=columns).fillna('')
def options(df,field):return sorted({str(x).strip() for x in df[field] if nonempty(x)},key=str.casefold)
def product_picker(df,prefix):
 codes=options(df,'code');names=options(df,'name')
 a,b=st.columns(2)
 with a: code=st.selectbox('Ürün kodu', ['Tümü']+codes,key=prefix+'code')
 with b: name=st.selectbox('Ürün adı / açıklaması',['Tümü']+names,key=prefix+'name')
 subset=df.copy()
 if code!='Tümü':subset=subset[subset.code.astype(str)==code]
 if name!='Tümü':subset=subset[subset.name.astype(str)==name]
 return subset
def label(df,i):
 r=df[df.record_id==i].iloc[0]
 return f'{i} | {r.code} | {r.supplier} | {r.price} {r.currency} | {r.origin}'

page=st.sidebar.radio('Sayfalar',['📥 Kaynakları Yükle','🔎 Ürün ve Tedarikçi Seç','✉️ Yeni MSG / CBD','💶 Fiyat Karşılaştır','📊 Dashboard'])
st.sidebar.caption('Seçimler doğrudan yüklenen kayıtlardan gelir. Canonical ID gerekmez.')
st.sidebar.caption('Kalıcı kullanım için PURCHASING_DB değişkeni kalıcı diskte olmalıdır.')
if page.startswith('📥'):
 st.subheader('Temel Excel verileri')
 st.info('Aylık satın alma dağılımı, fiyat listesi ve numune takip dosyalarını burada bir kez yükleyin. Aynı dosya yeniden eklenmez.')
 with st.form('excel'):
  files=st.file_uploader('Excel dosyaları',type=['xlsx','xlsm'],accept_multiple_files=True)
  go=st.form_submit_button('Dosyaları sırayla kaydet',type='primary')
 if go:
  for f in files or []:
   try:
    data=f.getvalue();rows,issues=extract_excel(data,f.name)
    if not rows:st.warning(f'{f.name}: Tanınan satır yok. {issues[:3]}');continue
    saved=save_base(c,f.name,data,rows)
    st.success(f'{f.name}: {len(rows)} satır '+('kaydedildi' if saved else '(önceden yüklü)'))
    if issues:st.caption(f'{len(issues)} inceleme uyarısı')
   except Exception as ex:st.error(f'{f.name}: {type(ex).__name__}: {ex}')
 st.subheader('Kayıtlı kaynaklar')
 display(sql('SELECT filename,count FROM base_imports ORDER BY filename'))
 st.metric('Excel satırı',int(c.execute('SELECT count(*) FROM base_rows').fetchone()[0]))
 st.markdown('### Yıllık net alım ve cari yıl tahmini')
 vr=sql("SELECT code,supplier,kind,year,month,quantity FROM base_rows WHERE kind='ACTUAL_MONTHLY'")
 if not vr.empty:
  estimates=pd.DataFrame(annualize(vr.to_dict('records')))
  year=st.selectbox('Yıl',sorted(estimates.year.unique(),reverse=True),key='upload_year')
  subset=estimates[estimates.year==year]
  a,b,d=st.columns(3)
  a.metric('Gerçekleşen net alım',f'{sum(subset.actual):,.0f}')
  b.metric('Yıllık tahmin / gerçekleşen',f'{sum(subset.annual):,.0f}')
  d.metric('Eksik ay uyarısı',int((subset.coverage=='REVIEW_MISSING_MONTHS').sum()))
  display(subset)
  classes=sql("SELECT name,kind,year,month,quantity FROM base_rows WHERE kind='ACTUAL_MONTHLY'")
  if not classes.empty:
   classes['code']=classes['name'].replace('', 'SINIF_BELIRSIZ');classes['supplier']='TÜM TEDARİKÇİLER'
   grouped=pd.DataFrame(annualize(classes.to_dict('records')))
   st.markdown('#### Malzeme sınıfına göre net alım')
   display(grouped[grouped.year==year])
  st.download_button('Hacim özetini indir',subset.to_csv(index=False).encode('utf-8-sig'),'hacim_ozeti.csv')
 else:st.caption('Henüz aylık satın alma satırı bulunmuyor.')
elif page.startswith('🔎'):
 st.subheader('Ürün ve tedarikçi kataloğu')
 st.write('İçe aktarılan Excel, MSG ve CBD kayıtlarını ürün kodu, ürün adı veya tedarikçiye göre süzün. Kimlik oluşturmanız gerekmez.')
 df=records()
 if df.empty:st.info('Önce kaynak dosyası yükleyin.')
 else:
  filtered=product_picker(df,'catalog')
  suppliers=options(filtered,'supplier')
  supplier=st.selectbox('Tedarikçi',['Tümü']+suppliers)
  if supplier!='Tümü':filtered=filtered[filtered.supplier==supplier]
  term=st.text_input('Serbest arama: kod, açıklama, firma veya dosya')
  if term:
   mask=filtered[['code','name','supplier','source']].astype(str).apply(lambda col:col.str.contains(term,case=False,regex=False)).any(axis=1)
   filtered=filtered[mask]
  a,b,d=st.columns(3);a.metric('Kayıt',len(filtered));b.metric('Ürün kodu',filtered.code.replace('',pd.NA).nunique());d.metric('Tedarikçi',filtered.supplier.replace('',pd.NA).nunique())
  display(filtered[['code','name','supplier','price','currency','quantity','year','kind','origin','source','location','status']])
  st.download_button('Filtrelenen kayıtları CSV indir',filtered.to_csv(index=False).encode('utf-8-sig'),'filtrelenen_kayitlar.csv','text/csv')
elif page.startswith('✉️'):
 st.subheader('Yeni MSG, EML veya CBD teklifleri')
 st.info('Dosyalar tek tek işlenir. Bulunan fiyatlar inceleme adayı olarak saklanır; eski e-posta zincirindeki fiyatların güncelliği otomatik garanti edilmez.')
 with st.form('quotes'):
  files=st.file_uploader('Teklif dosyaları',type=['msg','eml','xlsx'],accept_multiple_files=True)
  go=st.form_submit_button('Teklifleri sırayla işle',type='primary')
 if go:
  for f in files or []:
   try:
    blob=f.getvalue()
    if f.name.lower().endswith('.xlsx'):found,issues=extract_cbd(blob,f.name)
    else:found,issues=parse_mail(blob,f.name)
    saved=save_quotes(c,f.name,blob,found)
    st.success(f'{f.name}: {len(found)} aday, {len(issues)} uyarı'+(' (tekrar)' if not saved else ''))
    if found:display(pd.DataFrame(found))
    if issues:
     with st.expander(f'{f.name} uyarıları'):display(pd.DataFrame(issues))
   except Exception as ex:st.error(f'{f.name}: {type(ex).__name__}: {ex}')
 st.subheader('Teklif havuzu')
 display(sql('SELECT id,code,supplier,price,currency,sent_at,location,status FROM quotes ORDER BY id DESC'))
 st.caption('Fiyatı olmayan veya kodu belirsiz mesajlarda sıfır aday çıkabilir. Bu, mesajda teklif olmadığı anlamına gelmez.')
elif page.startswith('💶'):
 st.subheader('Fiyat karşılaştırması')
 df=records();df=df[df.code.astype(str).str.strip()!='']
 if df.empty:st.info('Önce Excel veya teklif yükleyin.')
 else:
  df=product_picker(df,'compare')
  supplier=st.multiselect('Karşılaştırılacak tedarikçiler',options(df,'supplier'),default=options(df,'supplier'))
  df=df[df.supplier.isin(supplier)]
  price=df[df.price.astype(str).str.strip()!=''].copy()
  volume=df[df.quantity.astype(str).str.strip()!=''].copy()
  st.markdown('#### Fiyat kayıtları (Excel + MSG/CBD)')
  display(price[['record_id','code','name','supplier','price','currency','origin','source','date','location','status']])
  st.markdown('#### Yıllık hacim kaynakları')
  display(volume[['record_id','code','supplier','quantity','year','month','kind','source']])
  st.caption('Farklı kodların aynı ürün olduğu varsayılmaz. Hacim seçimi aynı ürün kodu için yapılır; aylık kayıtları toplamadan önce dönem ve kapsamı doğrulayın.')
  if not volume.empty:
   summaries=pd.DataFrame(annualize(volume.to_dict('records')))
   if not summaries.empty:
    st.markdown('#### Dönem bazında gerçekleşen ve yıllıklaştırılmış hacim')
    display(summaries)
    st.caption('Cari yıl için payda, uygulamanın çalıştığı ayın bir önceki ayıdır. Geçmiş yıllar yıllıklaştırılmaz. Eksik aylar uyarı olarak kalır.')
  if len(price)>=2:
   price=price[price.price.apply(lambda x:amount(x) is not None and amount(x)>0)]
   ids=price.record_id.tolist()
   if len(ids)>=2:
    left,right=st.columns(2)
    with left:oldid=st.selectbox('Mevcut fiyat kaydı',ids,format_func=lambda i:label(price,i),key='old')
    with right:newid=st.selectbox('Alternatif fiyat kaydı',ids,index=min(1,len(ids)-1),format_func=lambda i:label(price,i),key='new')
    old=price[price.record_id==oldid].iloc[0];new=price[price.record_id==newid].iloc[0]
    if oldid==newid:st.warning('İki farklı fiyat kaydı seçin.')
    elif old.code!=new.code:st.warning('Farklı ürün kodları seçildi. Karşılaştırma yapılmaz.')
    elif old.currency!=new.currency or old.currency!='EUR':st.warning('Yalnızca aynı EUR/adet para birimi ve ölçü birimi doğrulanmış fiyatlar karşılaştırılır. Döviz dönüşümü otomatik yapılmaz.')
    else:
     relevant=volume[volume.code==old.code]
     suggested=0.0
     if len(relevant):
      summary=annualize(relevant.to_dict('records'))
      current=[x for x in summary if x['year']==date.today().year]
      if current:suggested=float(sum(x['annual'] for x in current))
     annual=st.number_input('Karşılaştırmada kullanılacak yıllık net alım (adet)',min_value=0.0,value=max(0.0,suggested),step=1.0,help='Cari yıl tahmini önerilir. Eksik ay ve kaynak kapsamını doğrulayın.')
     if len(relevant):st.caption('Yukarıdaki hacim kayıtlarını kullanarak bu miktarı doğrulayın.')
     if annual>0:
      res=compare(old.price,new.price,annual)
      a,b,d=st.columns(3);a.metric('Birim fark',f'{res["unit_difference"]:,.2f} EUR');b.metric('Fiyat avantajı',f'{res["price_difference_pct"]:.2f}%');d.metric('Yıllık potansiyel tasarruf',f'{res["potential_saving"]:,.2f} EUR')
     else:st.info('Tasarruf için yıllık net alım miktarını doğrulayın.')
  else:st.info('Bu filtre için en az iki fiyat kaydı gerekli.')
else:
 st.subheader('Dashboard ve veri kalitesi')
 df=records();a,b,d=st.columns(3)
 a.metric('Toplam kayıt',len(df));b.metric('Ürün kodu',df.code.replace('',pd.NA).nunique() if len(df) else 0);d.metric('Tedarikçi',df.supplier.replace('',pd.NA).nunique() if len(df) else 0)
 if len(df):
  kinds=df.groupby(['origin','kind']).size().reset_index(name='Kayıt')
  st.plotly_chart(px.bar(kinds,x='kind',y='Kayıt',color='origin',title='Kaynak ve kayıt türü'),use_container_width=True)
  st.markdown('#### Kaynaklara göre kayıt sayıları')
  display(df.groupby(['source','origin']).size().reset_index(name='Kayıt'))
  st.markdown('#### Fiyatların para birimi dağılımı')
  display(df[df.price.astype(str).str.strip()!=''].groupby('currency').size().reset_index(name='Kayıt'))
  volumes=pd.DataFrame(annualize(df[df.kind=='ACTUAL_MONTHLY'].to_dict('records')))
  if not volumes.empty:
   st.markdown('#### Yıllık hacim: gerçekleşen ve tahmin')
   year=st.selectbox('Hacim yılı',sorted(volumes.year.unique(),reverse=True),key='dashboard_year')
   view=volumes[volumes.year==year].copy()
   display(view)
   chart=view.head(30).copy();chart['annual']=chart.annual.astype(float)
   st.plotly_chart(px.bar(chart,x='code',y='annual',color='coverage',hover_data=['supplier','actual','months','missing_months'],title='Ürün bazında yıllık hacim'),use_container_width=True)
  st.markdown('#### İnceleme gereken teklifler')
  display(df[(df.origin=='MSG/CBD') & (df.status=='REVIEW_REQUIRED')])


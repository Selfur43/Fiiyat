"""Purchasing Intelligence Streamlit app (standalone compatible module set)."""
import streamlit as st
import pandas as pd
from decimal import Decimal
from excel_engine import extract_excel
from storage import save_records,all_records
from volume_engine import annualize
from fx_engine import to_eur
from cross_source_validator import validate_pair

st.set_page_config(page_title='Purchasing Intelligence',layout='wide')
st.title('Purchasing Intelligence | Fiyat Karşılaştırma Merkezi')
st.caption('Material No = Material Code | Material Name = Drawing No | SAP Code ayrı tutulur')
with st.expander('Excel kaynaklarını içe aktar',expanded=True):
    files=st.file_uploader('Excel dosyaları',type=['xlsx'],accept_multiple_files=True)
    if st.button('Dosyaları içe aktar',type='primary'):
        for f in files or []:
            try:
                rows,issues=extract_excel(f.getvalue(),f.name)
                if rows:
                    save_records(rows,f.name)
                    st.success(f'{f.name}: {len(rows)} kayıt aktarıldı.')
                else:st.warning(f'{f.name}: geçerli kayıt bulunamadı. Önceki kayıtlar korunuyor.')
                if issues:st.json(issues)
            except Exception as exc:st.error(f'{f.name}: {type(exc).__name__}: {exc}')
rows=all_records()
if not rows:st.info('Başlamak için Excel dosyası yükleyin.');st.stop()
df=pd.DataFrame(rows)
for col in ['material_no','material_name','supplier','kind','price','currency','year','quantity','effective_date','status','source','location','sap_code','description']:
    if col not in df:df[col]=''
st.subheader('Ürün ve tedarikçi kataloğu')
number_options=sorted(x for x in df.material_no.dropna().unique() if str(x).strip())
name_options=sorted(x for x in df.material_name.dropna().unique() if str(x).strip())
selected_no=st.selectbox('Material No / Material Code',['Tümü']+number_options)
selected_name=st.selectbox('Material Name / Drawing No',['Tümü']+name_options)
filtered=df.copy()
if selected_no!='Tümü':filtered=filtered[filtered.material_no==selected_no]
if selected_name!='Tümü':filtered=filtered[filtered.material_name==selected_name]
suppliers=sorted(x for x in filtered.supplier.dropna().unique() if str(x).strip())
selected_suppliers=st.multiselect('Tedarikçiler',suppliers,default=[])
if selected_suppliers:filtered=filtered[filtered.supplier.isin(selected_suppliers)]
columns=['material_no','material_name','description','sap_code','supplier','price','currency','quantity','year','effective_date','kind','source','location','status']
st.dataframe(filtered[columns],use_container_width=True,hide_index=True)
st.subheader('Yıllık net alım ve cari yıl tahmini')
volumes=annualize(rows)
if volumes:st.dataframe(pd.DataFrame(volumes),use_container_width=True,hide_index=True)
st.subheader('Fiyat karşılaştırması')
st.caption('Karşılaştırma yalnızca açıkça seçilen Material No üzerinde yapılır. Ürün adı boşsa doğrulama gerekir.')
if selected_no=='Tümü':st.info('Fiyat karşılaştırmak için yukarıdan bir Material No seçin.')
else:
    prices=filtered[filtered.kind=='PRICE'].copy()
    if prices.empty:st.warning('Bu ürün için fiyat kaydı yok.')
    else:
        use_fx=st.checkbox('USD fiyatlarını EUR cinsine dönüştür')
        rate=None
        if use_fx:
            rate=st.number_input('1 USD = kaç EUR? (doğrulanmış tarihli kur)',min_value=0.000001,value=0.9,step=0.01,format='%.6f')
            rate_date=st.date_input('Kur tarihi')
            st.warning('0,9 başlangıç değeri örnektir. Gerçek doğrulanmış kuru girmeden sonuçları karar için kullanmayın.')
        prices['price_eur']=prices.apply(lambda r:float(to_eur(r['price'],r['currency'],rate)) if to_eur(r['price'],r['currency'],rate) is not None else None,axis=1)
        st.dataframe(prices[['material_no','material_name','supplier','price','currency','price_eur','effective_date','source','location','status']],use_container_width=True,hide_index=True)
        st.info('En düşük fiyat otomatik onaylanmaz: tarih, fiyat birimi, ürün adı ve tedarikçi doğrulanmalıdır.')

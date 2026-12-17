Bu paket mevcut GitHub kodları elde olmadan hazırlanmış, kendi içinde çalışan alternatif bir Streamlit uygulamasıdır.
Mevcut app.py, storage.py vb. dosyaları YEDEKLEMEDEN üzerine yazmayın. Eski MSG/CBD ve dashboard akışları bu app.py içinde bulunmaz.
Kurulum: pip install streamlit pandas openpyxl; streamlit run app.py
Veri modeli: Material No/Material Code -> material_no; Material Name/Drawing NR -> material_name; SAP Code ve Description ayrı.
Önemli istisna: Görseldeki Türkçe satın alma tablosunda hem Malzeme No hem Malzeme Kodu var ve Malzeme Kodu metinsel ürün açıklaması taşıyor. Bu şablonda Malzeme Kodu material_name olarak yorumlanır. Bu varsayım gerçek satırlarda kontrol edilmelidir.
Yıllık pivot toplamları ANNUAL_ACTUAL olarak alınır; aylık veri uydurulmaz.
USD/EUR kuru kullanıcı tarafından doğrulanarak girilir. Otomatik piyasa kuru çekilmez.
Bu sürüm gerçek şirket dosyalarıyla ve mevcut proje bağımlılıklarıyla test edilmedi; örnek şema testleri yapıldı.

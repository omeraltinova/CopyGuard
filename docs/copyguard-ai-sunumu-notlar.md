# CopyGuard Sunum Notlari

## 1. Kapak

Bu projede CopyGuard adli bir sistem gelistirdik.
Amacimiz, Turkce ogrenci odevlerinde kopya, yeniden yazim ve kismi intihal durumlarini hibrit bir yapiyla tespit etmek.
Sistem son karari vermiyor; ogretmene inceleme yapmasi icin kanit sunuyor.

## 2. Problem

Bugun en buyuk sorun, cok sayida odevi tek tek manuel olarak karsilastirmanin zor olmasi.
Ustelik problem sadece birebir kopya degil; yeniden yazim ve parca tasima gibi durumlar da var.
Bu nedenle ogretmene hizli bir on eleme ve guvenilir kanit saglayan bir sistem gerekiyor.

## 3. Proje Ozeti

CopyGuard farkli dosya turlerinden metin cikarip Turkce metni isliyor.
Ardindan hibrit analizle supheli ciftleri buluyor ve bunlari raporlayabiliyor.
Yani sistemin gucu, hem metin isleme hem de raporlama tarafini birlikte sunmasi.

## 4. Literatur

Literaturde tek bir yontem yeterli olmuyor.
Klasik yontemler birebir kopyayi iyi yakalarken, yeni yaklasimlar anlam benzerligini daha iyi yakaliyor.
Biz de bu nedenle farkli yaklasimlari tek bir hibrit yapida birlestirdik.

## 5. Yontem

Akisimiz su sekilde: once metin cikariliyor, sonra bolumler ayriliyor, aday ciftler uretiliyor ve son olarak hibrit skor hesaplaniyor.
Gerekirse LLM de ek hakem olarak devreye girebiliyor.
Buradaki temel fikir, makinenin tek basina hukum vermesi degil, kanitlari bir araya getirmesi.

## 6. AI Bilesenleri

Burada bes ana sinyalimiz var: semantic, TF-IDF, chunk, MinHash ve section.
Her biri metnin farkli bir benzerlik yonunu olcuyor.
LLM ise bu ana skora dogrudan dahil degil; sadece gerektiginde ek yorum katmani olarak kullaniliyor.

## 7. Hibrit Benchmark

Hazirladigimiz benchmarkta sistem guclu benzerlikleri basarili sekilde yakaladi.
Ozellikle yakin kopya ve yeniden yazim iliskilerinde iyi sonuc verdi.
En guzel sonuc, ilgisiz belgelerde hic yanlis pozitif cikmamasi oldu.

## 8. Kisa Degerlendirme

Genel olarak sistem supheli ciftleri bulmada guclu.
Ancak daha zayif ve dolayli benzerliklerde hala gelistirme ihtiyaci var.
Yani sistem kullanilabilir durumda, ama daha iyi ayar ve daha genis testlerle guclendirilebilir.

## 9. Tesekkurler

Bu projede gorevleri iki kisi olarak paylastik.
Bir taraf daha cok cosine ve semantic similarity tarafinda, diger taraf ise MinHash ve exact copy tarafinda calisti.
Sonucta bu farkli yaklasimlari tek bir uygulamada birlestirmis olduk.

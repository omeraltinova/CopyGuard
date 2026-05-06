# CopyGuard Sunum Notlari

Bu dosya, slaytlar sirasinda kullanabilecegin daha detayli konusmaci notlarini icerir.
Metinler ezberlenecek kadar katı degil; sadece neyi hangi mantikla anlatacagini hatirlatmak icin hazirlandi.

## 1. Kapak

Bu slaytta projeyi tek cumlede tanitmak yeterli.
CopyGuard'in temel amaci, Turkce ogrenci odevleri arasindaki kopya, yeniden yazim ve kismi intihal durumlarini hibrit bir yaklasimla tespit etmek.
Burada ozellikle sunu vurgulayabilirsin: sistem cezalandirici bir karar mekanizmasi degil, ogretmene destek veren bir inceleme araci.
Yani amacimiz otomatik olarak "bu ogrenci kopya cekmis" demek degil, supheli ciftleri ogretmenin onune anlamli kanitlarla getirmek.

Kisa vurgu cumlesi:
"Bu projede amacimiz, Turkce odevlerde benzerlikleri otomatik sekilde bularak ogretmene zaman kazandiran bir karar destek sistemi gelistirmekti."

## 2. Problem

Burada problemi daha insani ve gercek sinif ortamina yakin anlatarak baslamak iyi olur.
Bir hocanin ayni derste onlarca odev teslim aldigini dusunelim. Bunlarin hepsini tek tek okuyup birbiriyle karsilastirmak hem yorucu hem de zaman alici.
Ustelik bugun intihal sadece birebir kopya seklinde ortaya cikmiyor. Ogrenci bazen metni yeniden yazarak, bazen bolumleri tasiyarak, bazen de ayni kaynagi benzer sekilde kullanarak benzerligi daha zor fark edilir hale getiriyor.

Bu slaytta uc noktayi net soyleyebilirsin:
1. Problem gercek ve zaman maliyetli.
2. Problem sadece birebir kopya degil.
3. Bu nedenle manuel incelemeye yardim eden akilli bir arac gerekli.

Kisa vurgu cumlesi:
"En buyuk ihtiyac, hocanin yerine karar veren bir sistem degil; hocaya hizli ve guvenilir bir on eleme sunan bir sistem."

## 3. Proje Ozeti

Bu slaytta sistemin ne yaptigini uc baslikta ozetliyorsun: girdi, analiz ve cikti.
Girdi tarafinda farkli dosya turlerini destekledigimizi, Turkce metni isledigimizi ve bolumleri ayirabildigimizi soyle.
Analiz tarafinda birden fazla sinyali bir araya getirerek hibrit bir karar yapisi kurdugumuzu vurgula.
Cikti tarafinda ise sadece skor vermedigimizi; supheli ciftleri, risk seviyesini, eslesen pasajlari ve raporlari gosterebildigimizi belirt.

Burada teknik detaya girmeden su cizgiyi korumak iyi olur:
"Sistem dosyayi alip sadece bir sayi uretmiyor; metni isliyor, supheli ciftleri buluyor ve ogretmenin inceleyebilecegi rapor haline getiriyor."

Kisa vurgu cumlesi:
"CopyGuard'in gucu sadece benzerlik bulmasinda degil, bu benzerligi raporlanabilir ve incelenebilir hale getirmesinde."

## 4. Literatur

Bu slaytta hocalarin duymak isteyecegi sey su: konuya sadece uygulama olarak bakmadiniz, mevcut yaklasimlari da anlamaya calistiniz.
Literaturde klasik yontemlerin, ornegin shingle, Jaccard, MinHash gibi yaklasimlarin daha cok yuzeysel benzerligi yakaladigini; TF-IDF'in ortak terim kullanimina baktigini; embedding tabanli yontemlerin ise anlam benzerligini daha iyi yakaladigini aciklayabilirsin.
LLM-as-judge yaklasimini da daha aciklayici ama maliyetli ve dikkatli kullanilmasi gereken bir katman olarak sunabilirsin.

Bu slaytin ana mesaji su olmali:
Tek bir yontem butun problemi cozmuyor. Bu yuzden bizim secimimiz, farkli yontemlerin guclu taraflarini bir araya getiren hibrit yapi oldu.

Kisa vurgu cumlesi:
"Literaturde tek bir sihirli cozum yok; bu yuzden biz de coklu sinyal kullanan hibrit bir yaklasim tercih ettik."

## 5. Yontem

Bu slaytta sistemin calisma akisini bastan sona kisaca anlatman gerekiyor.
Birinci adimda dosyalardan metin cikariyoruz.
Ikinci adimda metni normalize edip problem, literatur, sonuc gibi bolumleri ayiriyoruz.
Ucuncu adimda farkli yontemlerle supheli aday ciftler uretiyoruz.
Dorduncu adimda bu sinyalleri birlestirip hibrit skor olusturuyoruz.
Son adimda ise gerekirse LLM'i ek hakem olarak kullanabiliyoruz.

Burada ozellikle "makine son karari vermiyor" fikrini tekrar etmen iyi olur.
Aslinda sistemin yaptigi sey, farkli kanitlari bir araya getirip ogretmene duzenli bir inceleme zemini sunmak.

Kisa vurgu cumlesi:
"Yontemimizin temel mantigi, farkli sinyalleri birlestirip supheli ciftleri daha isabetli sekilde one cikarmak."

## 6. AI Bilesenleri

Bu slaytta her sinyalin farkli bir benzerlik turunu olctugunu anlatmalisin.
Semantic kisim, anlam yakinligini yakaliyor.
TF-IDF ortak terim ve ifade dagilimini olcuyor.
Chunk, eslesen pasajlarin ne kadar metne yayildigini gosteriyor.
MinHash birebir ya da birebire yakin kopyayi hizli buluyor.
Section ise benzerligin ayni bolumlerde toplanip toplanmadigina bakiyor.

LLM'i de ayri bir not olarak acikla:
LLM bu besli skora dogrudan dahil degil. Yalnizca gerekirse ek yorum ve siniflandirma katmani olarak kullaniliyor.
Bu ayrim onemli, cunku sistemin ana iskeleti yerel ve olculebilir sinyallerle calisiyor.

Kisa vurgu cumlesi:
"Her bilesen farkli bir benzerlik turunu olcuyor; bu yuzden tek bir skora bagli kalmak yerine coklu sinyal kullaniyoruz."

## 7. Hibrit Benchmark

Bu slaytta sayilari soylerken cok uzatmamak iyi olur ama mutlaka yoruma baglaman gerekir.
Bu benchmarkta sistemin 10 ciftin 9'unu dogru siniflandirdigini soyle.
Accuracy yuzde 90, precision yuzde 100 ve recall yuzde 83.3 cikti.
Buradaki en iyi nokta, hic yanlis pozitif cikmamasi. Yani ilgisiz belgeler supheli diye isaretlenmedi.

Ayrica sistemin yakin kopya ve yeniden yazim iliskilerinde iyi sonuc verdigini soyleyebilirsin.
Kacan tek ciftin ise daha zayif ve dolayli bir iliski oldugunu belirtmek yeterli.
Burada savunman gereken nokta su:
Sistem cok guclu benzerlikleri iyi yakaliyor, ama daha zayif iliskilerde gelistirme payi var.

Kisa vurgu cumlesi:
"Bu benchmarkta en sevindirici sonuc, hic yanlis pozitif olmamasi; en acik gelistirme alani ise en zayif supheli iliskileri kacirmamasi."

## 8. Kisa Degerlendirme

Bu slayt tum sunumun ozet yorumu gibi dusunulebilir.
Burada uc sey soylemek yeterli:
1. Sistem guclu benzerliklerde basarili.
2. Daha zayif ve dolayli iliskilerde iyilestirme gerekiyor.
3. Buna ragmen sistem, inceleme surecini hizlandiran kullanilabilir bir karar destek araci haline gelmis durumda.

Bu slaytta cok teknik konusmaya gerek yok.
Hatta daha sade bir dil daha iyi olur.

Kisa vurgu cumlesi:
"Genel olarak CopyGuard guclu bir baslangic ortaya koyuyor; sonraki adim, daha zor orneklerde de ayni guveni saglamak."

## 9. Tesekkurler

Bu slaytta projedeki gorev paylasimini kisa ve net sekilde anlatabilirsin.
Omer'in daha cok MinHash, exact copy, uygulama entegrasyonu ve run karsilastirma tarafinda calistigini; Semih'in ise cosine, semantic similarity, TF-IDF ve ilk hibrit skor tarafinda calistigini soylemek yeterli.
Burada detayli savunma yapmana gerek yok, sadece emek dagilimini gostermen yeterli.

Kapanis cumlesi olarak sakin bir tesekkurle bitirmek iyi olur.

Kisa vurgu cumlesi:
"Dinlediginiz icin tesekkur ederiz, sorularinizi memnuniyetle cevaplayabiliriz."

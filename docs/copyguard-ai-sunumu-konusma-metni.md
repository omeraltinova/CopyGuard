# CopyGuard Sunum Konusma Metni

Bu dosya, sunumu iki kisiye gore bolunmus sekilde ve slayt slayt hazirlanmis konusma metnini icerir.
Ilk 4 slayti Omer, sonraki 4 slayti Semih anlatacak sekilde duzenlenmistir.
Demo kismi bu metne dahil edilmemistir.

## Omer - Slayt 1

Merhaba, biz bu projede CopyGuard adli bir sistem gelistirdik.
Projemizin amaci, Turkce ogrenci odevlerinde kopya, yeniden yazim ve kismi intihal durumlarini hibrit bir yapay zeka yaklasimiyla tespit etmek.
Burada en onemli nokta su: sistem hocanin yerine karar vermiyor, hocaya inceleme yapabilmesi icin kanit sunuyor.

## Omer - Slayt 2

Bugun bu problemin onemli olmasinin en buyuk nedeni, cok sayida odevi manuel olarak karsilastirmanin artik zor hale gelmesi.
Bir hocanin ayni derste onlarca odev teslim aldigini dusunursek, bunlari tek tek okumak ve aralarindaki benzerlikleri fark etmek ciddi zaman aliyor.
Ustelik intihal sadece birebir kopya seklinde olmuyor.
Ogrenciler bazen metni yeniden yazarak, bazen belirli bolumleri tasiyarak, bazen de ayni kaynagi benzer sekilde kullanarak benzerligi daha zor gorulur hale getirebiliyor.
Bu nedenle biz, hocaya hizli bir on eleme yapabilecek bir arac uretmek istedik.

## Omer - Slayt 3

CopyGuard'in yaptigi isi kisaca uc adimda ozetleyebiliriz.
Ilk olarak sistem farkli dosya turlerinden metin cikariyor ve Turkce metni isliyor.
Ikinci olarak hibrit analizle supheli ciftleri buluyor.
Ucuncu olarak da bu ciftleri, risk duzeyi ve eslesen pasajlarla birlikte raporluyor.
Yani sistem sadece bir skor vermiyor; o skoru incelemeye uygun hale getiriyor.

## Omer - Slayt 4

Literatur tarafina baktigimizda tek bir yontemin yeterli olmadigini gorduk.
Klasik yontemler birebir kopyayi iyi yakaliyor ama yeniden yazim gibi durumlarda zayif kalabiliyor.
Anlam tabanli yeni yontemler ise semantik benzerligi daha iyi yakaliyor, fakat onlarin da kendi sinirlari var.
Bu nedenle biz literaturdeki farkli gucleri tek bir yapida birlestiren hibrit bir yontem secmis olduk.

## Semih - Slayt 5

Yontemimizin akisi kisaca su sekilde.
Once dosyalardan metin cikariyoruz.
Sonra metni normalize edip problem, literatur ve sonuc gibi bolumleri ayiriyoruz.
Ardindan farkli yontemlerle supheli aday ciftler uretiyoruz.
Son asamada da bu sinyalleri birlestirip hibrit bir skor hesapliyoruz.
Gerekirse LLM'i de ek bir hakem gibi kullanabiliyoruz.
Ama ana karar yapimiz LLM'e degil, yerel ve olculebilir sinyallere dayaniyor.

## Semih - Slayt 6

Sistemde bes temel sinyal var.
Semantic kisim, metinlerin anlam olarak ne kadar yakin olduguna bakiyor.
TF-IDF, ortak terim ve ifade kullanimini olcuyor.
Chunk, benzerligin metnin ne kadarina yayildigini gosteriyor.
MinHash, birebir veya birebire yakin kopyalari hizli sekilde buluyor.
Section ise benzerligin ayni bolumlerde toplanip toplanmadigina bakiyor.
Bu sinyaller birlikte kullanildigi icin, sistem tek bir yonteme bagli kalmiyor.

## Semih - Slayt 7

Benchmark sonucuna geldigimizde, bizim icin en onemli testlerden biri hibrit benchmark oldu.
Bu testte sistem 10 ciftin 9'unu dogru siniflandirdi.
Accuracy yuzde 90, precision yuzde 100 ve recall yuzde 83.3 olarak olculdu.
Buradaki en guzel sonuc, hic yanlis pozitif cikmamasi oldu.
Yani alakasiz belgeler supheli diye isaretlenmedi.
Ayrica yakin kopya ve yeniden yazim iliskileri de basarili sekilde bulundu.
Kacan tek cift ise daha zayif ve dolayli bir iliski tasiyan ornekti.

## Semih - Slayt 8

Bu sonuca gore genel degerlendirmemiz su oldu:
CopyGuard guclu benzerlikleri bulmada basarili.
Ozellikle dogrudan kopya, yakin kopya ve belirli yeniden yazim orneklerinde iyi sonuc veriyor.
Ancak daha zayif ve dolayli iliskilerde hala gelistirme ihtiyaci var.
Yani sistem simdiden kullanilabilir bir karar destek araci gibi davraniyor, ama daha genis testler ve daha iyi kalibrasyonla daha da guclendirilebilir.

## Semih - Kapanis

Son olarak katkilarimizi kisaca belirtmek istiyoruz.
Omer Faruk Altinova daha cok MinHash, shingling, exact eslesme ve uygulama entegrasyonu tarafinda calisti.
Ben ise cosine, semantic similarity, TF-IDF ve ilk hibrit skor yapisi tarafinda calistim.
Dinlediginiz icin tesekkur ederiz.

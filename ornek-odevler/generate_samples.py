"""Generate Turkish sample homework .docx files for testing the plagiarism detection pipeline.

Produces 9 files covering different intihal scenarios:

  Yapay Zeka konusu (5 dosya)
    1. yapay_zeka_original.docx        - Original (Ahmet Yilmaz)
    2. yapay_zeka_kopya.docx           - Kelime degisikligi ile kopya (Mehmet Demir)
    3. yapay_zeka_paraphrase.docx      - Anlam ayni, kelimeler farkli (Elif Arslan)
    4. yapay_zeka_kismi.docx           - 2 paragraf kopya, geri kalan ozgun (Can Yildiz)
    5. veri_yapilari.docx              - Tamamen alakasiz (Ayse Kaya)

  Iklim Degisikligi konusu (3 dosya)
    6. iklim_degisikligi_original.docx     - Original (Zeynep Sahin)
    7. iklim_degisikligi_kopya.docx        - Yuksek benzerlik (Cem Aksoy)
    8. iklim_degisikligi_ortak_kaynak.docx - Ayni referanslar, bagimsiz yazim (Pinar Demir)

  Algoritma konusu (1 dosya)
    9. algoritma_bagimsiz.docx         - veri_yapilari ile akraba ama bagimsiz (Mert Yildirim)

Beklenen MinHash ciftleri (Jaccard ~):
  yapay_zeka_original  <-> yapay_zeka_kopya          0.20-0.30  (kelime kopya)
  yapay_zeka_original  <-> yapay_zeka_kismi          0.10-0.18  (kismi kopya)
  yapay_zeka_paraphrase ile dusuk skor (paraphrase MinHash'ten kacar - LLM/embedding gerekir)
  iklim_original       <-> iklim_kopya               0.20-0.30
  iklim_ortak_kaynak   ile dusuk skor (ortak kaynak - LLM yargi gerekir)
"""

from docx import Document
from docx.shared import Pt
from pathlib import Path

OUT = Path(__file__).resolve().parent

# -- Helper -------------------------------------------------------------

def write_docx(filename: str, title: str, student: str, paragraphs: list[str]) -> None:
    doc = Document()
    style = doc.styles["Normal"]
    font = style.font
    font.name = "Calibri"
    font.size = Pt(12)

    doc.add_heading(title, level=1)
    p = doc.add_paragraph(f"Hazirlayan: {student}")
    p.style = doc.styles["Normal"]
    for para in paragraphs:
        doc.add_paragraph(para)
    doc.save(str(OUT / filename))
    print(f"  - {filename}")


# === KONU 1: YAPAY ZEKA ==============================================

# --- 1) Original -------------------------------------------------------

AI_TEXT = [
    (
        "Yapay zeka (AI), makinelerin insan benzeri bilissel yetenekler sergilemesini "
        "saglayan bir bilgisayar bilimi dalidir. Gunumuzde saglik, finans, egitim ve "
        "ulasim gibi bircok sektorde yapay zeka uygulamalari yaygin olarak kullanilmaktadir."
    ),
    (
        "Yapay zekanin en onemli alt dallarindan biri makine ogrenmesidir. Makine ogrenmesi, "
        "algoritmalarin verilerden ogrenerek tahminler yapmasini veya kararlar almasini saglar. "
        "Denetimli ogrenme, denetimsiz ogrenme ve pekistirmeli ogrenme olmak uzere uc ana "
        "kategoriye ayrilir."
    ),
    (
        "Derin ogrenme, cok katmanli yapay sinir aglari kullanarak karmasik problemleri cozmeyi "
        "amaclayan bir makine ogrenmesi yontemidir. Goruntu tanima, dogal dil isleme ve ses "
        "tanima gibi alanlarda cigir acici basarilar elde edilmistir. Ozellikle evrisimli sinir "
        "aglari (CNN) goruntu isleme gorevlerinde, tekrarlayan sinir aglari (RNN) ve transformer "
        "mimarileri ise dil isleme gorevlerinde ustun performans gostermektedir."
    ),
    (
        "Dogal dil isleme (NLP), bilgisayarlarin insan dilini anlamasini, yorumlamasini ve "
        "uretmesini saglayan bir yapay zeka alanidir. Buyuk dil modelleri (LLM) sayesinde "
        "metin cevirisi, ozetleme, soru cevaplama ve metin uretimi gibi gorevlerde insan "
        "seviyesine yakin performans elde edilmektedir."
    ),
    (
        "Yapay zeka teknolojilerinin yayginlasmasi beraberinde onemli etik sorunlari da "
        "getirmektedir. Veri gizliligi, algoritmik onyargi, is gucu piyasasina etkileri "
        "ve otonom silah sistemleri gibi konular, yapay zeka etiginin temel tartisma "
        "basliklarini olusturmaktadir. Avrupa Birligi'nin AI Act duzenlemesi, bu alandaki "
        "ilk kapsamli yasal cerceve olarak dikkat cekmektedir."
    ),
    (
        "Sonuc olarak, yapay zeka insanligin karsi karsiya oldugu en donusturucu teknolojilerden "
        "biridir. Bu teknolojinin faydalarini maksimize ederken risklerini minimize etmek icin "
        "disiplinler arasi is birligi, seffaf yonetisim mekanizmalari ve surekli egitim "
        "buyuk onem tasimaktadir."
    ),
]

# --- 2) Kelime kopyasi (yuksek MinHash benzerligi beklenir) ------------

AI_COPY = [
    (
        "Yapay zeka, makinelerin insana benzer bilissel kabiliyetler gostermesini "
        "mumkun kilan bir bilgisayar bilimi alanidir. Bugun saglik, finans, egitim ve "
        "ulasim gibi pek cok sektorde yapay zeka uygulamalari yogun bicimde kullanilmaktadir."
    ),
    (
        "Yapay zekanin en kritik alt alanlarindan biri makine ogrenmesidir. Makine ogrenmesi, "
        "algoritmalarin veri setlerinden ogrenerek cikarimlar yapmasini ve kararlar almasini "
        "saglar. Denetimli ogrenme, denetimsiz ogrenme ve pekistirmeli ogrenme seklinde uc "
        "ana kategoriye ayrilir."
    ),
    (
        "Derin ogrenme, cok katmanli yapay sinir aglari kullanarak karmasik problemleri cozmeyi "
        "amaclayan bir makine ogrenmesi yontemidir. Goruntu tanima, dogal dil isleme ve ses "
        "tanima gibi alanlarda cigir acici basarilar elde edilmistir. Ozellikle evrisimli sinir "
        "aglari (CNN) goruntu isleme gorevlerinde, tekrarlayan sinir aglari (RNN) ve transformer "
        "mimarileri ise dil isleme gorevlerinde ustun performans gostermektedir."
    ),
    #   ^^^ identical paragraph - deliberately kept the same
    (
        "Dogal dil isleme, bilgisayarlarin insan dilini kavramasini, yorumlamasini ve "
        "uretmesini amaclayan bir yapay zeka disiplinidir. Buyuk dil modelleri sayesinde "
        "metin cevirisi, ozetleme, soru cevaplama ve metin uretimi gibi gorevlerde insan "
        "duzeyine yakin basari elde edilmektedir."
    ),
    (
        "Yapay zeka teknolojilerinin yayginlasmasiyla birlikte onemli etik sorunlar da "
        "ortaya cikmaktadir. Veri mahremiyeti, algoritmik ayrimcilik, istihdam uzerindeki "
        "etkiler ve otonom silah sistemleri yapay zeka etiginin ana tartisma konularini "
        "olusturmaktadir. Avrupa Birligi'nin AI Act duzenlemesi bu alandaki ilk kapsamli "
        "yasal cerceve olarak one cikmaktadir."
    ),
    (
        "Sonuc olarak yapay zeka, insanligin yuzlestigi en donusturucu teknolojilerden biri "
        "olarak degerlendirilmektedir. Bu teknolojinin avantajlarini en ust duzeye cikarirken "
        "tehlikelerini asgariye indirmek icin disiplinler arasi is birligi, seffaf yonetisim "
        "mekanizmalari ve surekli egitim buyuk onem arz etmektedir."
    ),
]

# --- 3) Heavy paraphrase (anlam ayni, kelimeler farkli; MinHash KAYBEDER) --

AI_PARAPHRASE = [
    (
        "Insanin dusunme, ogrenme ve karar verme becerilerini bilgisayarlara kazandirmaya "
        "calisan bilim dali, kisaca AI olarak adlandirilmaktadir. Tibbi tani sistemlerinden "
        "borsa tahminlerine, ogrenci destek araclarindan otonom araclara kadar genis bir "
        "yelpazede bu teknolojinin izlerine rastlanmaktadir."
    ),
    (
        "Bu disiplinin omurgasini olusturan baslica yaklasim, makine ogrenmesi olarak bilinen "
        "veri tabanli ogrenme paradigmasidir. Soz konusu yontemde algoritmalar, eldeki ornekleri "
        "inceleyerek genelleme yapmayi ogrenir. Etiketli ornekle calisan, yapilari kendiliginden "
        "kesfeden ve odul-ceza geri bildirimine dayanan uc temel ogrenme bicimi mevcuttur."
    ),
    (
        "Sinir aglarinin derinlestirilmesiyle ortaya cikan modern modeller, kalip tanimadaki "
        "klasik engelleri asmistir. Fotograflari siniflandirmak, sesi metne donusturmek veya "
        "akici metin uretmek artik mumkun hale gelmistir. Konvolusyon esasli mimariler "
        "gorseller icin, zaman serileri ve dikkat tabanli yapilar ise dil ve sira tabanli "
        "veriler icin tercih edilen secenekler arasindadir."
    ),
    (
        "Insan diliyle bilgisayarlar arasindaki kopruyu kuran NLP, son birkac yilda buyuk dil "
        "modellerinin yukselisiyle birlikte hizli bir donusum yasamistir. Bir dilden bir baska "
        "dile aktarim, uzun belgeleri kisaltma, soru-cevap arayuzleri ve otonom yazim asistanlari "
        "bugun gunluk hayatin parcasi olmustur."
    ),
    (
        "Bu teknoloji ne kadar guclu olursa olsun, beraberinde tartismali sosyal ve ahlaki "
        "sorulari da getirmektedir. Kisisel verilerin nereye gittigi, modellerin tarihsel "
        "onyargilari pekistirip pekistirmedigi, beyaz yakali mesleklerin gelecegi ve savas "
        "alanindaki otonom kararlar arastirmacilarin gundeminde sik sik yer almaktadir. "
        "Bu kaygilari ele almak isteyen Avrupa Birligi, kapsamli bir mevzuat sureci yurutmustur."
    ),
    (
        "Yapay zeka cagimizda en degisken etkiye sahip arac konumundadir. Toplumsal kazancin "
        "yuksek, zararin dusuk olmasi icin akademinin, sektorun ve kamunun ortak masada "
        "bulusmasi gerekmektedir. Bu cabaya ek olarak hesap verebilir bir denetim mekanizmasi "
        "ve toplumun bu konuda bilinclendirilmesi de en az teknik gelisim kadar kritiktir."
    ),
]

# --- 4) Kismi kopya (2 paragraf orijinalden, gerisi ozgun) ------------

AI_PARTIAL = [
    (
        "Bu odevde yapay zekanin temellerini ve gunumuzdeki yansimalarini ele alacagim. "
        "Lisede tanistigim bu kavram, universitede ders olarak karsima cikinca daha derin "
        "incelenmeyi hak ettigini gosterdi. Asagidaki bolumlerde teknik temellere ve guncel "
        "uygulamalara deginecegim."
    ),
    # Kopyalanan paragraf #3 (verbatim) -- AI_TEXT'ten birebir alindi:
    (
        "Derin ogrenme, cok katmanli yapay sinir aglari kullanarak karmasik problemleri cozmeyi "
        "amaclayan bir makine ogrenmesi yontemidir. Goruntu tanima, dogal dil isleme ve ses "
        "tanima gibi alanlarda cigir acici basarilar elde edilmistir. Ozellikle evrisimli sinir "
        "aglari (CNN) goruntu isleme gorevlerinde, tekrarlayan sinir aglari (RNN) ve transformer "
        "mimarileri ise dil isleme gorevlerinde ustun performans gostermektedir."
    ),
    # Kopyalanan paragraf #4 (verbatim):
    (
        "Dogal dil isleme (NLP), bilgisayarlarin insan dilini anlamasini, yorumlamasini ve "
        "uretmesini saglayan bir yapay zeka alanidir. Buyuk dil modelleri (LLM) sayesinde "
        "metin cevirisi, ozetleme, soru cevaplama ve metin uretimi gibi gorevlerde insan "
        "seviyesine yakin performans elde edilmektedir."
    ),
    # Buradan sonrasi tamamen ozgun:
    (
        "Kendi deneyimlerime gelince, kucuk bir el yazisi rakam tanima projesi yaparak "
        "konuyu somutlastirmaya calistim. MNIST veri setini kullandim ve PyTorch ile basit "
        "bir CNN egittim. Ilk denemelerimde test dogrulugum yuzde seksenlerde kalirken "
        "ogrenme oranini ve batch boyutunu ayarladiktan sonra yuzde doksan dokuza yaklastim. "
        "Bu kucuk deney, hiperparametrelerin ne kadar belirleyici oldugunu net biçimde gosterdi."
    ),
    (
        "Universitedeki kulup faaliyetlerinde arkadaslarimla birlikte bir Turkce duygu analizi "
        "uygulamasi gelistirdik. Twitter'dan toplanan yaklasik on bin tweet uzerinde calistik "
        "ve manuel etiketleme yaptik. Onemli bir dersimiz, veri kalitesinin model secmek "
        "kadar kritik oldugu yonundeydi: dengesiz siniflar duzeltilince modelimizin F1 skoru "
        "ciddi sekilde artti."
    ),
    (
        "Sonuc itibariyle yapay zeka konusunu ders kitaplarindan okumak ile bizzat denemek "
        "arasinda buyuk bir fark vardir. Tavsiyem, en azindan kucuk bir veri setiyle baslayip "
        "egitim, dogrulama ve test asamalarini elle yasamaktir. Bu yaklasim sayesinde teorik "
        "bilgi pratik refleksle pekisecektir."
    ),
]

# === KONU 2: VERI YAPILARI (negative control) ===========================

DS_TEXT = [
    (
        "Veri yapilari, bilgisayar biliminde verilerin organize edilmesi ve depolanmasi "
        "icin kullanilan yapilardir. Dogru veri yapisinin secimi, bir programin performansini "
        "dogrudan etkiler. Temel veri yapilari arasinda diziler, bagli listeler, yiginlar, "
        "kuyruklar, agaclar ve cizgeler bulunur."
    ),
    (
        "Zaman ve mekan karmasikligi, bir algoritmanin ne kadar verimli oldugunu olcmek "
        "icin kullanilan iki onemli metriktir. Buyuk O notasyonu, en kotu durum senaryosunda "
        "algoritmanin performansini ifade eder. Ornegin ikili arama algoritmasi O(log n) "
        "karmasikliga sahipken, dogrusal arama O(n) karmasikliga sahiptir."
    ),
    (
        "Bagli listeler, her dugumun bir veri alani ve bir sonraki dugume isaret eden bir "
        "referans icerdigi dinamik veri yapilaridir. Tek yonlu, cift yonlu ve dairesel "
        "bagli listeler olmak uzere farkli turleri bulunur."
    ),
    (
        "Yigin (stack), LIFO (Son Giren Ilk Cikar) prensibiyle calisan bir veri yapisidir. "
        "Push ve pop islemleri ile eleman eklenip cikarilir. Fonksiyon cagrilari, geri alma "
        "islemleri ve parantez eslestirme gibi bircok uygulamada kullanilir."
    ),
    (
        "Kuyruk (queue), FIFO (Ilk Giren Ilk Cikar) prensibiyle calisir. Enqueue ve dequeue "
        "islemleri ile yonetilir. Isletim sistemlerindeki surec siralamasi, yazici kuyrugu "
        "ve ag paket yonetimi gibi alanlarda yaygin olarak kullanilmaktadir."
    ),
    (
        "Agaclar, hiyerarsik veri organizasyonu saglayan dogrusal olmayan veri yapilaridir. "
        "Ikili arama agaclari (BST), AVL agaclari, kirmizi-siyah agaclar ve B-agaclari "
        "en sik kullanilan agac turleri arasindadir. Dengeli agaclar O(log n) arama, "
        "ekleme ve silme karmasikligi sunar."
    ),
    (
        "Cizgeler, dugumler ve bu dugumleri birlestiren kenarlardan olusan guclu veri "
        "yapilaridir. Yonlu ve yonsuz cizgelerin yani sira agirlikli cizgeler de sikca "
        "kullanilir. GPS navigasyonu, sosyal ag analizi ve ag akis problemleri cizge "
        "teorisinin pratik uygulama alanlaridir."
    ),
]

# === KONU 3: IKLIM DEGISIKLIGI ==========================================

# --- 6) Original -------------------------------------------------------

CLIMATE_TEXT = [
    (
        "Iklim degisikligi, atmosferdeki sera gazlarinin artmasiyla birlikte uzun donemli "
        "sicaklik ve hava olaylarinda gozlenen kalici degisimleri ifade eden bir kavramdir. "
        "Sanayi devriminden bu yana fosil yakit kullanimi, ormansizlasma ve tarimsal "
        "uygulamalarin yan etkisiyle karbondioksit, metan ve azot oksit konsantrasyonlari "
        "kayda deger sekilde yukselmistir."
    ),
    (
        "Hukumetlerarasi Iklim Degisikligi Paneli (IPCC) altinci degerlendirme raporu, "
        "kuresel ortalama sicakligin sanayi oncesi donemden bu yana yaklasik 1.1 derece "
        "Celsius arttigini ortaya koymustur. Mevcut emisyon politikalari surdugu takdirde "
        "yuzyilin sonunda 2 derece esiginin asilmasi yuksek olasilik olarak gorulmektedir."
    ),
    (
        "Iklim degisikliginin etkileri yalnizca sicaklik artisindan ibaret degildir. Kutuplardaki "
        "buzullarin erimesiyle birlikte deniz seviyesi yukselmekte, kiyi sehirleri risk altina "
        "girmektedir. Asiri yagis ve kuraklik gibi olaylarin sikligi artmakta, bicim degistiren "
        "tarim takvimleri gida guvenligini tehdit etmektedir."
    ),
    (
        "2015 yilinda imzalanan Paris Anlasmasi, kuresel sicaklik artisini sanayi oncesi "
        "doneme gore 1.5 derece ile sinirlama hedefini benimsemistir. Anlasmaya taraf 196 "
        "ulke, ulusal olarak belirlenmis katki taahhutleri (NDC) sunarak emisyon azaltim "
        "planlarini her bes yilda bir guncellemekle yukumludur."
    ),
    (
        "Cozum yolaklari arasinda yenilenebilir enerji yatirimlari, enerji verimliligi "
        "iyilestirmeleri, elektrikli ulasimin yayginlastirilmasi ve dogaya dayali cozumler "
        "one cikmaktadir. Ruzgar ve gunes enerjisi maliyetleri son on yilda dramatik bicimde "
        "dusmus, fosil yakitlarla rekabet edebilir hale gelmistir."
    ),
    (
        "Bireysel tuketim aliskanliklarinin yaninda sistemsel donusumler de zorunludur. "
        "Karbon fiyatlandirma mekanizmalari, yesil finansman araclari ve dongusel ekonomi "
        "yaklasimlari, dusuk karbonlu bir gelecege gecisin temel taslarini olusturmaktadir."
    ),
]

# --- 7) Iklim kelime kopyasi (yuksek MinHash) -------------------------
# Strateji: 1 paragraf birebir, gerisinde minimal kelime degisikligi.

CLIMATE_COPY = [
    (
        "Iklim degisikligi, atmosferdeki sera gazlarinin artmasiyla birlikte uzun donemli "
        "sicaklik ve hava olaylarinda gozlenen kalici degisimleri tanimlayan bir kavramdir. "
        "Sanayi devriminden bu yana fosil yakit tuketimi, ormansizlasma ve tarimsal "
        "uygulamalarin sonucunda karbondioksit, metan ve azot oksit konsantrasyonlari "
        "belirgin sekilde yukselmistir."
    ),
    (
        "Hukumetlerarasi Iklim Degisikligi Paneli (IPCC) altinci degerlendirme raporu, "
        "kuresel ortalama sicakligin sanayi oncesi donemden bu yana yaklasik 1.1 derece "
        "Celsius arttigini ortaya koymustur. Mevcut emisyon politikalari surdugu takdirde "
        "yuzyilin sonunda 2 derece esiginin asilmasi yuksek olasilik olarak gorulmektedir."
    ),
    # Birebir kopya paragraf - AI_COPY'deki gibi:
    (
        "Iklim degisikliginin etkileri yalnizca sicaklik artisindan ibaret degildir. Kutuplardaki "
        "buzullarin erimesiyle birlikte deniz seviyesi yukselmekte, kiyi sehirleri risk altina "
        "girmektedir. Asiri yagis ve kuraklik gibi olaylarin sikligi artmakta, bicim degistiren "
        "tarim takvimleri gida guvenligini tehdit etmektedir."
    ),
    (
        "2015 yilinda imzalanan Paris Anlasmasi, kuresel sicaklik artisini sanayi oncesi "
        "doneme gore 1.5 derece ile sinirlama hedefini benimsemistir. Anlasmaya taraf 196 "
        "ulke, ulusal olarak belirlenmis katki taahhutleri sunarak emisyon azaltim "
        "planlarini her bes yilda bir yenilemekle yukumludur."
    ),
    (
        "Cozum yolaklari arasinda yenilenebilir enerji yatirimlari, enerji verimliligi "
        "calismalari, elektrikli ulasimin yayginlastirilmasi ve dogaya dayali cozumler "
        "one cikmaktadir. Ruzgar ve gunes enerjisi maliyetleri son on yilda dramatik bicimde "
        "dusmus, fosil yakitlarla rekabet edebilir hale gelmistir."
    ),
    (
        "Bireysel tuketim aliskanliklarinin yaninda sistemsel donusumler de zorunludur. "
        "Karbon fiyatlandirma mekanizmalari, yesil finansman araclari ve dongusel ekonomi "
        "yaklasimlari, dusuk karbonlu bir gelecege gecisin temel direklerini olusturmaktadir."
    ),
]

# --- 8) Ortak kaynak (ayni IPCC/Paris referanslari, bagimsiz dil) ------

CLIMATE_COMMON = [
    (
        "Cocuklugumda yazlari serin gecen koyumde son birkac yildir klimasiz oturulamaz hale "
        "gelmesi, iklim degisikligini benim icin somut bir mesele yapti. Bu odevde konuyu "
        "akademik kaynaklara dayanarak incelemeye karar verdim."
    ),
    (
        "Birlesmis Milletler bunyesindeki Hukumetlerarasi Iklim Degisikligi Paneli'nin "
        "yayimladigi son rapor, gezegenimizin sicakliginin sanayilesme oncesine kiyasla "
        "yaklasik bir derece artmis oldugunu vurguluyor. Rapora gore agresif bir azaltim "
        "olmadigi takdirde 2100 yili itibariyla artisin iki dereceyi gecmesi kuvvetle muhtemel."
    ),
    (
        "Pratikte ne yapildigi sorusuna gelince, 2015 Paris zirvesinde varilan uzlasi "
        "akilliminda canlanmaktadir. Burada belirlenen 1.5 derece hedefi, taraf devletlerin "
        "her bes senede bir yeni emisyon planlari aciklamasini gerektirmektedir. Ne yazik ki "
        "sunulan planlarin toplami su an itibariyla bu hedefi tutturmaya yetmemektedir."
    ),
    (
        "Bireysel olarak ulasim ve tuketim tercihlerimi gozden gecirdigimde, et tuketimini "
        "haftada bir-iki gune indirmenin ve toplu tasimaya yonelmenin karbon ayak izine "
        "anlamli katkisi oldugunu fark ettim. Yine de bunlarin sadece basit baslangic "
        "adimlari oldugu ortadadir."
    ),
    (
        "Asil belirleyici olan, hukumetlerin enerji altyapisini donusturmesidir. Turkiye'de "
        "guneslenme suresi ve ruzgar potansiyeli yuksek olmasina ragmen kurulu kapasitenin "
        "hala buyuk kismini fosil kaynaklar olusturmaktadir. Bu denkleme tesvik politikalari "
        "ile yon vermek mumkundur."
    ),
    (
        "Sonuc olarak iklim sorununu cozmek hem bireysel farkindalik hem de kolektif politika "
        "iradesi gerektiren cok katmanli bir meseledir. Akademik literaturun isaret ettigi "
        "yon bellidir; geriye sadece uygulamak kalmaktadir."
    ),
]

# === KONU 4: ALGORITMA (akraba ama bagimsiz) ===========================

ALGO_TEXT = [
    (
        "Algoritma, belirli bir problemi cozmek veya bir gorevi yerine getirmek icin tasarlanmis "
        "adim adim talimatlar dizisidir. Iyi bir algoritmanin tasarimi, problemin dogru "
        "analizinden ve uygun veri modelinin secilmesinden gecer."
    ),
    (
        "Siralama algoritmalari, bilgisayar biliminin en cok calisilmis konularindan biridir. "
        "Kabarcik siralama egitim amacli ogretilse de buyuk veri setlerinde verimsizdir. "
        "Pratikte hizli siralama (quicksort) ve birlestirme siralamasi (mergesort) tercih edilir; "
        "Python'un yerlesik fonksiyonlari ise Timsort algoritmasini kullanmaktadir."
    ),
    (
        "Arama algoritmalari arasinda en bilineni ikili aramadir. Sirali bir koleksiyon uzerinde "
        "calisarak hedefi her adimda yari yariya daraltir ve logaritmik zaman karmasikligi sunar. "
        "Sirali olmayan veri setlerinde ise dogrusal arama disinda secenek azdir."
    ),
    (
        "Dinamik programlama, ayni alt problemlerin birden fazla kez cozulmesini onleyen "
        "guclu bir tekniktir. Fibonacci dizisi, sirt cantasi ve en uzun ortak alt dizi gibi "
        "klasik problemler bu yaklasimla verimli sekilde cozulmektedir. Ozyinelemeli formul "
        "ile not alma (memoization) birlestirildiginde ustel zaman polinom zamana inebilmektedir."
    ),
    (
        "Acgozlu (greedy) algoritmalar her adimda yerel optimumu secerek nihai bir cozum "
        "uretmeye calisirlar. Kruskal ve Prim algoritmalari minimum kapsayan agac problemini, "
        "Dijkstra algoritmasi ise tek kaynakli en kisa yol problemini cozer."
    ),
    (
        "Algoritmik karmasiklik analizi, akademik bir egzersiz olmaktan cok pratik bir "
        "mucessestir. Yuksek olcekteki sistemlerde kotu secimlerin maliyeti hizla katlanir. "
        "Bu nedenle yazilim muhendislerinin Big-O notasyonunu sezgisel olarak ic dunyalarinda "
        "tasimasi beklenmektedir."
    ),
]

# == Generate ===========================================================

if __name__ == "__main__":
    print("Ornek odev dosyalari olusturuluyor...\n")

    # Yapay Zeka konusu
    write_docx("yapay_zeka_original.docx",   "Yapay Zeka ve Guncel Uygulamalari",         "Ahmet Yilmaz", AI_TEXT)
    write_docx("yapay_zeka_kopya.docx",      "Yapay Zeka ve Modern Kullanim Alanlari",    "Mehmet Demir", AI_COPY)
    write_docx("yapay_zeka_paraphrase.docx", "Yapay Zekaya Genel Bir Bakis",              "Elif Arslan",  AI_PARAPHRASE)
    write_docx("yapay_zeka_kismi.docx",      "Yapay Zeka Uzerine Kisa Bir Inceleme",      "Can Yildiz",   AI_PARTIAL)

    # Veri Yapilari (negatif kontrol)
    write_docx("veri_yapilari.docx", "Veri Yapilari ve Algoritma Analizine Giris", "Ayse Kaya", DS_TEXT)

    # Iklim Degisikligi konusu
    write_docx("iklim_degisikligi_original.docx",     "Iklim Degisikligi: Sebepler ve Cozumler", "Zeynep Sahin", CLIMATE_TEXT)
    write_docx("iklim_degisikligi_kopya.docx",        "Iklim Krizinin Boyutlari",                 "Cem Aksoy",    CLIMATE_COPY)
    write_docx("iklim_degisikligi_ortak_kaynak.docx", "Iklim Degisikligi Hakkinda",               "Pinar Demir",  CLIMATE_COMMON)

    # Algoritma (veri yapilari ile akraba ama bagimsiz)
    write_docx("algoritma_bagimsiz.docx", "Algoritma Tasarimi ve Karmasiklik", "Mert Yildirim", ALGO_TEXT)

    print(f"\n{len(list(OUT.glob('*.docx')))} dosya '{OUT.name}/' altina yazildi.")

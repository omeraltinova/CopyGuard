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
        "ulasim gibi bircok sektorde yapay zeka uygulamalari yaygin olarak kullanilmaktadir. "
        "1950'lerde Alan Turing'in 'Hesaplayabilir Makineler ve Zeka' makalesiyle temelleri "
        "atilan bu alan, gunumuzde milyarlarca dolarlık bir endüstriye donusmustur. "
        "Turkiye'de de universiteler ve teknoloji firmalari yapay zeka arastirmalarına "
        "giderek artan yatirimlar yapmaktadir."
    ),
    (
        "Yapay zekanin tarihsel gelisimine baktigimizda, birden fazla 'kis donemi' yasandigini "
        "goruruz. 1970'lerde ve 1980'lerde fonlarin kesilmesiyle arastirmalar yavastadi; "
        "ancak 1990'lardan itibaren veri bollugunun ve islemci gucunun artmasiyla yeni bir "
        "ivme kazanildi. 2012 yilinda AlexNet modelinin ImageNet yarismasinda elde ettigi "
        "muazzam basari, derin ogrenme caginin resmi acilisi olarak kabul edilmektedir. "
        "Bu tarihten sonra akademik yayinlarin ve sanayi yatirimlarinin hacmi katlanarak buyudu."
    ),
    (
        "Yapay zekanin en onemli alt dallarindan biri makine ogrenmesidir. Makine ogrenmesi, "
        "algoritmalarin verilerden ogrenerek tahminler yapmasini veya kararlar almasini saglar. "
        "Denetimli ogrenme, denetimsiz ogrenme ve pekistirmeli ogrenme olmak uzere uc ana "
        "kategoriye ayrilir. Denetimli ogrenme, etiketli veri ile calisirken; denetimsiz "
        "ogrenme, verideki gizli kaliplari kendi kendine kesfeder. Pekistirmeli ogrenme ise "
        "bir ajanin ortamla etkilesim kurarak odulunu maksimize edecek strateji ogrenmesini saglar. "
        "Bu uc paradigmanin karisimi olan yari-denetimli ve oz-denetimli ogrenme yaklasimlari "
        "da son yillarda giderek populer olmaktadir."
    ),
    (
        "Derin ogrenme, cok katmanli yapay sinir aglari kullanarak karmasik problemleri cozmeyi "
        "amaclayan bir makine ogrenmesi yontemidir. Goruntu tanima, dogal dil isleme ve ses "
        "tanima gibi alanlarda cigir acici basarilar elde edilmistir. Ozellikle evrisimli sinir "
        "aglari (CNN) goruntu isleme gorevlerinde, tekrarlayan sinir aglari (RNN) ve transformer "
        "mimarileri ise dil isleme gorevlerinde ustun performans gostermektedir. "
        "Batch normalization, dropout ve residual connection gibi teknikler, cok derin aglarin "
        "basariyla egitilmesini mumkun kilmistir. GPU ve TPU gibi ozel donanim birimleri de "
        "derin ogrenme modellerinin pratik hayata gecisini hizlandiran kritik unsurlar arasindadir."
    ),
    (
        "Gerceklestirimsel yapay zeka ile teorik yapay zeka arasindaki ayrim, alanin kritik "
        "tartisma noktalarindan birini olusturmaktadir. Dar yapay zeka (ANI), belirli bir "
        "gorevi ustun performansla yerine getirebilirken genel yetenekten yoksundur. Genel "
        "yapay zeka (AGI) ise insan duzeyinde evrensel zeka hedefini temsil etmekte olup "
        "henuz hayata gecirilememiştir. Bazi arastirmacilar AGI'nin bu yuzyil icerisinde "
        "mumkun olacagini savunurken, diger uzmanlar bu hedefe ulasilmasinin cok daha zor "
        "ve uzun vadeli bir surec gerektirdigini one surmektedir."
    ),
    (
        "Dogal dil isleme (NLP), bilgisayarlarin insan dilini anlamasini, yorumlamasini ve "
        "uretmesini saglayan bir yapay zeka alanidir. Buyuk dil modelleri (LLM) sayesinde "
        "metin cevirisi, ozetleme, soru cevaplama ve metin uretimi gibi gorevlerde insan "
        "seviyesine yakin performans elde edilmektedir. GPT, BERT, T5 ve LLaMA gibi modeller "
        "milyarlarca parametreyi iceren transformer mimarisine dayanmaktadir. Bu modeller "
        "on-egitim (pre-training) ve ince ayar (fine-tuning) iki asamali yaklasimla gelistirilir; "
        "istem muhendisligi (prompt engineering) ise bu modellerin etkin kullaniminda kritik "
        "bir beceri olarak one cikmistir."
    ),
    (
        "Goruntu isleme ve bilgisayarla goru alanlari, yapay zekanin en somut basarilarini "
        "sergiledigi alanlarin basinda gelmektedir. Yuz tanima, tibbi goruntu analizi, otonom "
        "surusteki nesne algilama ve sanayi kusur tespiti bu alanin guncel uygulamalarina "
        "ornek teskil etmektedir. Nesne algilama icin YOLO (You Only Look Once) ve "
        "Faster R-CNN gibi algoritmalar gercek zamanli sistemlerde yaygin sekilde "
        "kullanilmaktadir. Medikal goruntu analizinde derin ogrenme modellerinin kanser "
        "tespitinde uzman doktor performansini gecer noktaya ulastigi bazi calismalarda "
        "gosterilmistir; ancak klinik kabul surecleri etik ve yasal cerceveler gerektirmektedir."
    ),
    (
        "Pekistirmeli ogrenme, oyun oynamadan robot kontrolune uzanan genis bir uygulama "
        "yelpazesine sahiptir. DeepMind'in gelistirdigi AlphaGo ve AlphaZero programlari, "
        "Go ve satranc gibi karmasik oyunlarda insan sampiyonlarini yenerek pekistirmeli "
        "ogrenmenin gucunu tum dunyaya gostermistir. OpenAI'nin Dota 2 icin gelistirdigi "
        "OpenAI Five sistemi ise cok etkenli isbirligi gerektiren ortamlarda bile ustin "
        "performans sergilenebilecegini ispat etmistir. Robotik alanda sim-to-real transfer "
        "teknikleri, sanalda ogrenilenin fiziksel robota aktarilmasini saglamaktadir."
    ),
    (
        "Yapay zeka teknolojilerinin yayginlasmasi beraberinde onemli etik sorunlari da "
        "getirmektedir. Veri gizliligi, algoritmik onyargi, is gucu piyasasina etkileri "
        "ve otonom silah sistemleri gibi konular, yapay zeka etiginin temel tartisma "
        "basliklarini olusturmaktadir. Avrupa Birligi'nin AI Act duzenlemesi, bu alandaki "
        "ilk kapsamli yasal cerceve olarak dikkat cekmektedir. Yuksek riskli uygulamalar "
        "icin siki denetim onerilirken, genel amacli yapay zeka sistemleri de duzenleme "
        "kapsamina alinmistir. ABD'de ise buyuk teknoloji sirketlerinin oz duzenleme "
        "taahhutleri uzerine tartismalar surmektedir. Turkiye'de TUBITAK ve Cumhurbaskanligi "
        "Dijital Donusum Ofisi koordinasyonuyla ulusal yapay zeka stratejisi hayata gecirilmekte, "
        "ancak denetim altyapisinin guclendirilmesi konusunda hala yol alinmasi gereken "
        "mesafe oldugu uzmanlar tarafindan vurgulanmaktadir."
    ),
    (
        "Yapay zeka arastirmalarinda aciklanabilirlik (XAI), son yillarda onem kazanan bir "
        "alt alan haline gelmistir. Karar agirliklari milyarlarca parametreye dagilan siyah "
        "kutu modeller, ozellikle tibbi teshis ve hukuki kararlar gibi yuksek riskli alanlarda "
        "sorgulanmaktadir. LIME, SHAP ve dikkat gorselleştirmesi gibi tekniklerin bu boslugu "
        "doldurmaya calistigi gorulmektedir. Avrupa Birligi'nin Genel Veri Koruma Tuzugu "
        "(GDPR) kapsaminda bireylerin algoritmik kararlar hakkinda aciklama talep etme hakkina "
        "sahip oldugu da bu tartismalara ekstra bir hukuki boyut katmaktadir."
    ),
    (
        "Sonuc olarak, yapay zeka insanligin karsi karsiya oldugu en donusturucu teknolojilerden "
        "biridir. Bu teknolojinin faydalarini maksimize ederken risklerini minimize etmek icin "
        "disiplinler arasi is birligi, seffaf yonetisim mekanizmalari ve surekli egitim "
        "buyuk onem tasimaktadir. Bilgisayar bilimleri, ekonomi, hukuk, felsefe ve sosyal "
        "bilimler gibi farkli alanlarin kesisim noktasinda sekillenen bu teknoloji, yalnizca "
        "teknik bir mesele olmaktan cikarak toplumsal bir donu sum sorunsalina donusmustir. "
        "Gelecek nesillerin bu teknoloji ile saglikli bir birliktelik kurabilmesi; elestirel "
        "dusunce, veri okuryazarligi ve etik farkindaligin erken yaslarda kazandirilmasina baglidir."
    ),
]

# --- 2) Kelime kopyasi (yuksek MinHash benzerligi beklenir) ------------

AI_COPY = [
    (
        "Yapay zeka, makinelerin insana benzer bilissel kabiliyetler gostermesini "
        "mumkun kilan bir bilgisayar bilimi alanidir. Bugun saglik, finans, egitim ve "
        "ulasim gibi pek cok sektorde yapay zeka uygulamalari yogun bicimde kullanilmaktadir. "
        "1950'lerde Alan Turing'in 'Hesaplayabilir Makineler ve Zeka' calismasi ile temeli "
        "atilan bu alan, gun itibariyle milyarlarca dolarin yatirildigi devasa bir endüstriye "
        "evrilmistir. Turkiye'de de universiteler ile teknoloji sirketleri yapay zeka "
        "arastirmalarına giderek buyuyen butceler ayirmaktadir."
    ),
    (
        "Yapay zekanin tarihsel seyrini inceledigimizde, bircok 'kis donemi' ile karsilastigimizi "
        "gorulebilir. 1970'lerde ve 1980'lerde finansmanin azalmasiyla calismalar durakladi; "
        "ne var ki 1990'lardan itibaren veri artisi ve hesaplama gucunun yukselisiyle yeniden "
        "hiz kazanildi. 2012 yilinda AlexNet'in ImageNet yarismasindaki muazzam basarisi, "
        "derin ogrenme doneminin fiili startini simgelemektedir. "
        "Bu tarihten sonra akademik yayinlarin ve sanayi yatirimlarinin buyuklugu surekli artti."
    ),
    (
        "Yapay zekanin en kritik alt alanlarindan biri makine ogrenmesidir. Makine ogrenmesi, "
        "algoritmalarin veri setlerinden ogrenerek cikarimlar yapmasini ve kararlar almasini "
        "saglar. Denetimli ogrenme, denetimsiz ogrenme ve pekistirmeli ogrenme seklinde uc "
        "ana kategoriye ayrilir. Denetimli ogrenme etiketli orneklerle ilerlerken, denetimsiz "
        "ogrenme verideki gizli kalip ve yapilari kendi kendine cikartir. Pekistirmeli ogrenme "
        "ise bir ajanin cevresiyle etkilesip odulunu buyutecek politika ogrenmesini mumkun kilar. "
        "Yari-denetimli ve oz-denetimli ogrenme yaklasimlarinin da giderek yayginlastigi gorulmektedir."
    ),
    (
        "Derin ogrenme, cok katmanli yapay sinir aglari kullanarak karmasik problemleri cozmeyi "
        "amaclayan bir makine ogrenmesi yontemidir. Goruntu tanima, dogal dil isleme ve ses "
        "tanima gibi alanlarda cigir acici basarilar elde edilmistir. Ozellikle evrisimli sinir "
        "aglari (CNN) goruntu isleme gorevlerinde, tekrarlayan sinir aglari (RNN) ve transformer "
        "mimarileri ise dil isleme gorevlerinde ustun performans gostermektedir. "
        "Batch normalization, dropout ve residual connection gibi teknikler, cok derin aglarin "
        "basariyla egitilmesini mumkun kilmistir. GPU ve TPU gibi ozel donanim birimleri de "
        "derin ogrenme modellerinin pratik hayata gecisini hizlandiran kritik unsurlar arasindadir."
    ),
    #   ^^^ identical paragraph - deliberately kept the same
    (
        "Dar yapay zeka ile genel yapay zeka arasindaki karsilastirma, alanin onemli "
        "tarisma eksenleri arasinda yer almaktadir. ANI olarak da bilinen dar zeka, "
        "ozgul bir gorevi ustun performansla sunarken genel kapasiteden yoksun kalir. "
        "AGI olarak adlandirilan genel yapay zeka ise insan olceginde evrensel zekay "
        "temsil etmekte, henuz gerceklestirilememiş bir hedef olmaya devam etmektedir. "
        "Bazi uzmanlar AGI'ye bu yuzyil ulasilabilecegini ileri surerken, pek cogu "
        "bunun cok daha uzun ve cekisli bir yol gerektirdigini savunmaktadir."
    ),
    (
        "Dogal dil isleme, bilgisayarlarin insan dilini kavramasini, yorumlamasini ve "
        "uretmesini amaclayan bir yapay zeka disiplinidir. Buyuk dil modelleri sayesinde "
        "metin cevirisi, ozetleme, soru cevaplama ve metin uretimi gibi gorevlerde insan "
        "duzeyine yakin basari elde edilmektedir. GPT, BERT, T5 ve LLaMA gibi mimariler "
        "milyarlarca parametreli transformer yapisini esas almaktadir. On-egitim ve ince ayar "
        "seklinde iki asamali yaklasimla gelistirilen bu modellerde istem muhendisligi "
        "etkin kullanim icin temel bir yetkinlik olarak one cikmistir."
    ),
    (
        "Goruntu isleme ile bilgisayarla goru, yapay zekanin en elle tutulur kazanimlarini "
        "sergiledigi sahalar arasinda yer almaktadir. Yuz tanima, medikal goruntu degerlendirme, "
        "otonom suruste nesne algilama ve uretim hatti kusur kontrolu bu alanin guncel "
        "uygulama orneklerinden bazilaridir. Gercek zamanli sistemlerde YOLO ve Faster R-CNN "
        "gibi algoritmalar genis kullanim alani bulmaktadir. Kanser tespitindeki bazi "
        "calismalarda derin ogrenme modellerinin uzman hekim dogruluğunu asabildigi bildirilmis; "
        "bununla birlikte klinik onay surecleri etik ve duzenleyici cerceveler icinde sekillenmektedir."
    ),
    (
        "Pekistirmeli ogrenme, oyun stratejisinden robot hareketine uzanan genis bir kullanim "
        "yelpazesi sunmaktadir. DeepMind'in AlphaGo ve AlphaZero projeleri, Go ve satrancta "
        "insan sampiyonlarini gecerek bu paradigmanin gucunu kanitlamistir. OpenAI Five ise "
        "cok oyunculu isbirlikci oyunlarda dahi ustin basari sergilenebilegini ortaya koymustur. "
        "Robotik alanda sim-to-real transfer, sanalda edinilen politikanin fiziksel platforma "
        "aktarilmasini olanaklı kilmaktadir."
    ),
    (
        "Yapay zeka teknolojilerinin yayginlasmasiyla birlikte onemli etik sorunlar da "
        "ortaya cikmaktadir. Veri mahremiyeti, algoritmik ayrimcilik, istihdam uzerindeki "
        "etkiler ve otonom silah sistemleri yapay zeka etiginin ana tartisma konularini "
        "olusturmaktadir. Avrupa Birligi'nin AI Act duzenlemesi bu alandaki ilk kapsamli "
        "yasal cerceve olarak one cikmaktadir. Yuksek riskli uygulamalara katı gozetim "
        "onerilirken, genel amacli yapay zeka modelleri de kapsama dahil edilmistir. "
        "ABD'de ise buyuk teknoloji devlerinin gonullü taahhutleri tartisma gundeminde "
        "kalmaktadir. Turkiye'de TUBITAK ve Dijital Donusum Ofisi ong orculugunde yurutülen "
        "ulusal strateji sureci devam etmekte, ancak denetim altyapisinin pekistirilmesi "
        "konusunda uzmanlar daha fazla adim atilmasi gerektigini vurgulamaktadir."
    ),
    (
        "XAI yani aciklanabilir yapay zeka, son yillarda on plana cikan kritik bir alt disiplin "
        "olusturmaktadir. Milyarlarca parametreye dagilan karar agirliklari olan kara kutu "
        "modeller, teshis ve hukuki karar mekanizmalari gibi hassas alanlarda sorgulanir hale "
        "gelmistir. LIME, SHAP ve dikkat haritasi gorselleştirme gibi yontemler bu uçurumu "
        "kapatmaya yoneliktir. GDPR'nin algoritmik kararlar icin aciklama hakkini guvence "
        "altina almasi konuya ek bir hukuki boyut katmaktadir."
    ),
    (
        "Sonuc olarak yapay zeka, insanligin yuzlestigi en donusturucu teknolojilerden biri "
        "olarak degerlendirilmektedir. Bu teknolojinin avantajlarini en ust duzeye cikarirken "
        "tehlikelerini asgariye indirmek icin disiplinler arasi is birligi, seffaf yonetisim "
        "mekanizmalari ve surekli egitim buyuk onem arz etmektedir. Bilgisayar bilimi, "
        "hukuk, iktisat, felsefe ve sosyal bilimlerin kesistigi noktada bicim bulan bu "
        "teknoloji, salt teknik bir sorudan toplumsal bir donusum meselesine evrilmistir. "
        "Gelecek kusaklarin saglikli bir insan-makine birlikteligine ulasabilmesi icin "
        "elestirisel dusunce, veri okuryazarligi ve etik bilincin erken yasta kazandirilmasi gerekmektedir."
    ),
]

# --- 3) Heavy paraphrase (anlam ayni, kelimeler farkli; MinHash KAYBEDER) --

AI_PARAPHRASE = [
    (
        "Insanin dusunme, ogrenme ve karar verme becerilerini bilgisayarlara kazandirmaya "
        "calisan bilim dali, kisaca AI olarak adlandirilmaktadir. Tibbi tani sistemlerinden "
        "borsa tahminlerine, ogrenci destek araclarindan otonom araclara kadar genis bir "
        "yelpazede bu teknolojinin izlerine rastlanmaktadir. 20. yuzyilin ortasindan bu yana "
        "gelisimini surduran bu alan, matematikten felsefeye, psikolojiden muhendislige uzanan "
        "multidisipliner bir yapiya sahiptir."
    ),
    (
        "Gecmise baktigimizda, alanda birden fazla ilerleme-gerileme dalgasinin yasandigi "
        "anlasilmaktadir. Arastirma fonlarinin azaldigi donelerde tempo dusmus; bilgisayar "
        "donaniminin ucuzlamasi ve veri birikiminin hizlanmasiyla yeniden ivme kazanilmistir. "
        "2012'de gerceklesen kiyaslamali goruntu tanimi kirilma noktasi, gunumuz derin ogrenme "
        "devriminin sembolik baslangicinı isaretlemektedir. O tarihten sonra bilimsel makale ve "
        "kurumsal yatirim hacimleri hizla yukseldi."
    ),
    (
        "Bu disiplinin omurgasini olusturan baslica yaklasim, makine ogrenmesi olarak bilinen "
        "veri tabanli ogrenme paradigmasidir. Soz konusu yontemde algoritmalar, eldeki ornekleri "
        "inceleyerek genelleme yapmayi ogrenir. Etiketli ornekle calisan, yapilari kendiliginden "
        "kesfeden ve odul-ceza geri bildirimine dayanan uc temel ogrenme bicimi mevcuttur. "
        "Bu paradigmalarin hibrit kombinasyonlari olan yari-denetimli ve oz-denetimli yaklasimlar "
        "da son donemde giderek daha fazla arastirma ilgisi cekmektedir."
    ),
    (
        "Sinir aglarinin derinlestirilmesiyle ortaya cikan modern modeller, kalip tanimadaki "
        "klasik engelleri asmistir. Fotograflari siniflandirmak, sesi metne donusturmek veya "
        "akici metin uretmek artik mumkun hale gelmistir. Konvolusyon esasli mimariler "
        "gorseller icin, zaman serileri ve dikkat tabanli yapilar ise dil ve sira tabanli "
        "veriler icin tercih edilen secenekler arasindadir. Katmanlar arasi ogrenilebilir "
        "normalizasyon ve artik baglantılar gibi yenilikler de aglarin derinlesmesini mumkun kilmistir."
    ),
    (
        "Ozgul gorevlerde ustun performans gosteren sistemler ile insan benzeri genel zekaya "
        "sahip hipotenetik sistemler arasindaki gerilim, alanin en temel felsefi tartismasinı "
        "olusturmaktadir. Dar kapsamli uygulamalar bugun etrafimizi sararken, genel zeka "
        "henuz gerceklestirilemez bir ufuk olarak kalmaktadir. Bu noktada arastirmacilarin "
        "tahminleri onlarca yildan birkac nesle uzanan genis bir yelpazede dagılmaktadir."
    ),
    (
        "Insan diliyle bilgisayarlar arasindaki kopruyu kuran NLP, son birkac yilda buyuk dil "
        "modellerinin yukselisiyle birlikte hizli bir donusum yasamistir. Bir dilden bir baska "
        "dile aktarim, uzun belgeleri kisaltma, soru-cevap arayuzleri ve otonom yazim asistanlari "
        "bugun gunluk hayatin parcasi olmustur. Yuz milyarlarca parametreye ulasan bu modeller, "
        "internet olcekli veri uzerinde egitilerek insan dilini olasiliksal bir bicimdce modeller; "
        "bu durum hem buyuleyici olanaklari hem de gercek anlamanin dogasiyla ilgili derin "
        "felsefi sorulari beraberinde getirmektedir."
    ),
    (
        "Sanal oyun ortamlarindan gercek dunya robotigine uzanan pekistirmeli ogrenme, "
        "deneme-yanilmayla ogrenen ajanlarin en guclu araclarinden biri haline gelmistir. "
        "Satranc, Go ve video oyunlarinda insanust performans gosteren sistemler, bu yaklaşimin "
        "karmasi ve belirsiz ortamlarda ne kadar islevsel olabildigini gosterdi. Fiziksel "
        "robotlarin sanalda edinilen politikalari gercek dunyaya aktarmasi ise sim-to-real "
        "transfer arastirmalarinin odak noktasi olmaya devam etmektedir."
    ),
    (
        "Bu teknoloji ne kadar guclu olursa olsun, beraberinde tartismali sosyal ve ahlaki "
        "sorulari da getirmektedir. Kisisel verilerin nereye gittigi, modellerin tarihsel "
        "onyargilari pekistirip pekistirmedigi, beyaz yakali mesleklerin gelecegi ve savas "
        "alanindaki otonom kararlar arastirmacilarin gundeminde sik sik yer almaktadir. "
        "Bu kaygilari ele almak isteyen Avrupa Birligi, kapsamli bir mevzuat sureci yurutmustur. "
        "Ulkemizde de bu konulardaki farkindaligin artmasi ve hukuksal cercevelerin "
        "guclendirilmesi gerekmektedir."
    ),
    (
        "Siyah kutu modellerin acilmasi ve kararlarinin anlasilmasi, XAI alaninin temel motivasyonunu "
        "olusturmaktadir. Bir doktorun veya hakimin algoritmik bir karari neden sorgulamadigini "
        "anlayabilmesi, sistemin toplumsal meşruiyeti acisından kritiktir. Gradyan tabanli "
        "gorselleştirmeler, yerel lineer yaklasimlar ve Shapley deger dagilimlari bu amaca "
        "hizmet eden arastirma kollarini olusturmaktadir."
    ),
    (
        "Yapay zeka cagimizda en degisken etkiye sahip arac konumundadir. Toplumsal kazancin "
        "yuksek, zararin dusuk olmasi icin akademinin, sektorun ve kamunun ortak masada "
        "bulusmasi gerekmektedir. Bu cabaya ek olarak hesap verebilir bir denetim mekanizmasi "
        "ve toplumun bu konuda bilinclendirilmesi de en az teknik gelisim kadar kritiktir. "
        "Bireylerin dijital haklarini ve algoritmik sistemler karsisindaki konumlarini anlamasi, "
        "demokratik bir toplumun vazgecilmez kosullarindan biri haline gelmektedir."
    ),
]

# --- 4) Kismi kopya (2 paragraf orijinalden, gerisi ozgun) ------------

AI_PARTIAL = [
    (
        "Bu odevde yapay zekanin temellerini ve gunumuzdeki yansimalarini ele alacagim. "
        "Lisede tanistigim bu kavram, universitede ders olarak karsima cikinca daha derin "
        "incelenmeyi hak ettigini gosterdi. Asagidaki bolumlerde teknik temellere ve guncel "
        "uygulamalara deginecegim. Yapay zekanin tarihsel arka planini kisaca verdikten sonra "
        "makine ogrenmesi, derin ogrenme ve dogal dil isleme alt basliklarini ele alacak, "
        "son bolumde ise kisisel projelerimden edindigim deneyimleri paylasacagim."
    ),
    (
        "Yapay zeka fikrinin kokleri, 1950'lere dayanan Turing testi tartismasina kadar uzanmaktadir. "
        "Ancak gunumuz anlayisiyla yapay zeka, veri odakli makine ogrenmesi paradigmasiyla "
        "sekillenmistir. 1990'larda istatistiksel yontemlerin on plana cikmasi, 2000'lerde "
        "kernel yontemlerinin yukselisi ve 2010'larda derin ogrenmenin patlamasi bu gelisimin "
        "ana durak taslaridir. Her donusumde hesaplama gucu ile veri miktari belirleyici rol oynamistir."
    ),
    # Kopyalanan paragraf (verbatim) -- AI_TEXT'ten birebir alindi:
    (
        "Derin ogrenme, cok katmanli yapay sinir aglari kullanarak karmasik problemleri cozmeyi "
        "amaclayan bir makine ogrenmesi yontemidir. Goruntu tanima, dogal dil isleme ve ses "
        "tanima gibi alanlarda cigir acici basarilar elde edilmistir. Ozellikle evrisimli sinir "
        "aglari (CNN) goruntu isleme gorevlerinde, tekrarlayan sinir aglari (RNN) ve transformer "
        "mimarileri ise dil isleme gorevlerinde ustun performans gostermektedir. "
        "Batch normalization, dropout ve residual connection gibi teknikler, cok derin aglarin "
        "basariyla egitilmesini mumkun kilmistir. GPU ve TPU gibi ozel donanim birimleri de "
        "derin ogrenme modellerinin pratik hayata gecisini hizlandiran kritik unsurlar arasindadir."
    ),
    # Kopyalanan paragraf (verbatim):
    (
        "Dogal dil isleme (NLP), bilgisayarlarin insan dilini anlamasini, yorumlamasini ve "
        "uretmesini saglayan bir yapay zeka alanidir. Buyuk dil modelleri (LLM) sayesinde "
        "metin cevirisi, ozetleme, soru cevaplama ve metin uretimi gibi gorevlerde insan "
        "seviyesine yakin performans elde edilmektedir. GPT, BERT, T5 ve LLaMA gibi modeller "
        "milyarlarca parametreyi iceren transformer mimarisine dayanmaktadir. Bu modeller "
        "on-egitim (pre-training) ve ince ayar (fine-tuning) iki asamali yaklasimla gelistirilir; "
        "istem muhendisligi (prompt engineering) ise bu modellerin etkin kullaniminda kritik "
        "bir beceri olarak one cikmistir."
    ),
    # Buradan sonrasi tamamen ozgun:
    (
        "Kendi deneyimlerime gelince, kucuk bir el yazisi rakam tanima projesi yaparak "
        "konuyu somutlastirmaya calistim. MNIST veri setini kullandim ve PyTorch ile basit "
        "bir CNN egittim. Ilk denemelerimde test dogrulugum yuzde seksenlerde kalirken "
        "ogrenme oranini ve batch boyutunu ayarladiktan sonra yuzde doksan dokuza yaklastim. "
        "Bu kucuk deney, hiperparametrelerin ne kadar belirleyici oldugunu net bicimde gosterdi. "
        "Ayrica farkli aktivasyon fonksiyonlarini (ReLU, Sigmoid, Tanh) karsilastirarak ReLU'nun "
        "derin aglarda gradyan kaybini azaltmadaki ust unlugunü gozlemledim."
    ),
    (
        "Universitedeki kulup faaliyetlerinde arkadaslarimla birlikte bir Turkce duygu analizi "
        "uygulamasi gelistirdik. Twitter'dan toplanan yaklasik on bin tweet uzerinde calistik "
        "ve manuel etiketleme yaptik. Onemli bir dersimiz, veri kalitesinin model secmek "
        "kadar kritik oldugu yonundeydi: dengesiz siniflar duzeltilince modelimizin F1 skoru "
        "ciddi sekilde artti. Bununla birlikte, sosyal medya dilinin kisaltmalar, emojiler "
        "ve argolarla dolu dogasi, on isleme adimlarinin ne kadar onemli oldugunu da acikca ortaya koydu."
    ),
    (
        "Yapay zekanin etik boyutlarini da goz ardi etmemek gerekir. Kendi projemizde bile "
        "veri toplama sirasinda kullanici gizliligine dair sorularla yuzlestik. Kamuya acik "
        "tweetleri egitim verisi olarak kullanmanin etik sinirlarini tartistik ve anonim "
        "hale getirme tekniklerini inceledik. Bu deneyim, teknik bilginin yaninda etik "
        "duyarliliginin da bir yazilim muhendisi icin kac inimaz oldugunu gostermistir."
    ),
    (
        "Sonuc itibariyle yapay zeka konusunu ders kitaplarindan okumak ile bizzat denemek "
        "arasinda buyuk bir fark vardir. Tavsiyem, en azindan kucuk bir veri setiyle baslayip "
        "egitim, dogrulama ve test asamalarini elle yasamaktir. Bu yaklasim sayesinde teorik "
        "bilgi pratik refleksle pekisecektir. Alanda ilerlemeyi hedefleyenler icin matematik "
        "temeli (ozellikle lineer cebir, olasilik ve turev hesabi) ile programlama yetkinliginin "
        "birlikte gelistirilmesi en saglam yol olarak gorunmektedir."
    ),
]

# === KONU 2: VERI YAPILARI (negative control) ===========================

DS_TEXT = [
    (
        "Veri yapilari, bilgisayar biliminde verilerin organize edilmesi ve depolanmasi "
        "icin kullanilan yapilardir. Dogru veri yapisinin secimi, bir programin performansini "
        "dogrudan etkiler. Temel veri yapilari arasinda diziler, bagli listeler, yiginlar, "
        "kuyruklar, agaclar ve cizgeler bulunur. Her veri yapisi; ekleme, silme, erisim ve "
        "arama islemlerinde farkli performans gosterir; dolayisiyla problemin dogasina gore "
        "dogru tercih yapilmasi yazilim muhendisligi acisından kritik bir beceridir."
    ),
    (
        "Dizi (array), bellekte ardisik alanlar kaplar ve O(1) rastgele erisim sunar. "
        "Ancak boyutu onceden belirlenmesi gereken statik dizilerin yaninda, dinamik diziler "
        "(ArrayList, Python listesi) gerektiginde yeniden boyutlanabilir. Ekleme ve silme "
        "islemleri ortada yapildiginda O(n) zaman maliyeti ortaya cikar; bu durum bagli "
        "listelerle karsilastirmali degerlendirme yapilmasini zorunlu kilar."
    ),
    (
        "Zaman ve mekan karmasikligi, bir algoritmanin ne kadar verimli oldugunu olcmek "
        "icin kullanilan iki onemli metriktir. Buyuk O notasyonu, en kotu durum senaryosunda "
        "algoritmanin performansini ifade eder. Ornegin ikili arama algoritmasi O(log n) "
        "karmasikliga sahipken, dogrusal arama O(n) karmasikliga sahiptir. Omega notasyonu "
        "en iyi durumu, Theta notasyonu ise sikisi siniri ifade etmek icin kullanilir. "
        "Pratik uygulamalarda ortalama durum analizi genellikle en kotu durumdan daha "
        "anlamli bilgi saglamaktadir."
    ),
    (
        "Bagli listeler, her dugumun bir veri alani ve bir sonraki dugume isaret eden bir "
        "referans icerdigi dinamik veri yapilaridir. Tek yonlu, cift yonlu ve dairesel "
        "bagli listeler olmak uzere farkli turleri bulunur. Bagli listelerde basa ekleme "
        "O(1) iken ortaya ekleme O(n)'dir. Ön bellege uyumluluk (cache locality) acisindan "
        "dizilerden geride kalan bagli listeler, sik ekleme-silme gerektiren senaryolarda "
        "tercih sebebi olmaya devam etmektedir."
    ),
    (
        "Yigin (stack), LIFO (Son Giren Ilk Cikar) prensibiyle calisan bir veri yapisidir. "
        "Push ve pop islemleri ile eleman eklenip cikarilir. Fonksiyon cagrilari, geri alma "
        "islemleri ve parantez eslestirme gibi bircok uygulamada kullanilir. Derleyiciler "
        "ifade agaclarini olusturirken ve web tarayicilarinda geri-ileri navigasyon gecmisi "
        "tutulurken de yigin yapisina basvurulur. Hem dizi hem de bagli liste uzerinde "
        "etkin sekilde gerceklestirilebilir."
    ),
    (
        "Kuyruk (queue), FIFO (Ilk Giren Ilk Cikar) prensibiyle calisir. Enqueue ve dequeue "
        "islemleri ile yonetilir. Isletim sistemlerindeki surec siralamasi, yazici kuyrugu "
        "ve ag paket yonetimi gibi alanlarda yaygin olarak kullanilmaktadir. Cift uclu "
        "kuyruk (deque) hem on hem de arkadan ekleme-cikarma imkani sunar. Oncelik kuyrugu "
        "(priority queue) ise elemanlari deger siralamasina gore isleme alir; heap veri "
        "yapisi bu amac icin en yaygin temel olarak kullanilmaktadir."
    ),
    (
        "Agaclar, hiyerarsik veri organizasyonu saglayan dogrusal olmayan veri yapilaridir. "
        "Ikili arama agaclari (BST), AVL agaclari, kirmizi-siyah agaclar ve B-agaclari "
        "en sik kullanilan agac turleri arasindadir. Dengeli agaclar O(log n) arama, "
        "ekleme ve silme karmasikligi sunar. Derinlemesine arama (DFS) ve genislemesine "
        "arama (BFS), agac gezme islemlerinin temel algoritmalaridir. Dosya sistemleri, "
        "XML/JSON parcalayicilar ve veritabani indeks yapilari agac yapilarinin gercek "
        "dunyadan taninmis ornekleridir."
    ),
    (
        "Hash tablolari, anahtar-deger cifterini O(1) ortalama karmasiklikla saklamak icin "
        "tasarlanmis yapi lardi. Iyi bir karma fonksiyonu, anahtarlari esit olaslikla "
        "hucrelere dagitmali ve carpismalar (collision) en aza indirilmelidir. Carpismalar "
        "zincir yontemi ya da acik adresleme ile cozulebilir. Python sozlukleri ve kume (set) "
        "nesneleri, gercek dunya kodunda en sik karsilasilan hash tablosu ornekleri arasindadir."
    ),
    (
        "Cizgeler, dugumler ve bu dugumleri birlestiren kenarlardan olusan guclu veri "
        "yapilaridir. Yonlu ve yonsuz cizgelerin yani sira agirlikli cizgeler de sikca "
        "kullanilir. GPS navigasyonu, sosyal ag analizi ve ag akis problemleri cizge "
        "teorisinin pratik uygulama alanlaridir. Komsu listesi temsili seyrek cizgeler icin "
        "verimli olurken, komsu matrisi yogun cizgelerde tercih edilir. BFS en kisa yolu "
        "agirliksiz cizgelerde bulurken, Dijkstra negatif kenar olmayan agirlikli cizgeler "
        "icin cozum sunar."
    ),
    (
        "Veri yapilari secimi, gercek dunya yazilim gelistirme surecinde algoritmik dusuncenin "
        "somutlastigi noktadir. Bir arama motorunun tersine cevrilen indeksi, bir sosyal agin "
        "arkadas onerisi veya bir e-ticaret platformunun sepet yonetimi; hepsinin altinda "
        "ozenle secilmis veri yapilari yatar. Buyuk olcekli sistemlerde yanlis bir tercih "
        "diger tum optimizasyon calismalarini anlamsiz kilabilir. Bu nedenle mucerret gibi "
        "gorunen veri yapilari bilgisi, modern yazilim muhendisliginin cekirdegini olusturmaktadir."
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
        "kayda deger sekilde yukselmistir. Atmosferdeki CO2 konsantrasyonu, sanayi oncesi "
        "280 ppm seviyesinden gunumuzde 420 ppm'in ustune cikmis; bu deger son 800.000 yilin "
        "en yuksegidir."
    ),
    (
        "Hukumetlerarasi Iklim Degisikligi Paneli (IPCC) altinci degerlendirme raporu, "
        "kuresel ortalama sicakligin sanayi oncesi donemden bu yana yaklasik 1.1 derece "
        "Celsius arttigini ortaya koymustur. Mevcut emisyon politikalari surdugu takdirde "
        "yuzyilin sonunda 2 derece esiginin asilmasi yuksek olasilik olarak gorulmektedir. "
        "Rapor ayrica deniz seviyesi yukselisini, okyanus asitlenmesini ve biyocesvitlilik "
        "kayiplarini da iklim krizinin eslik eden unsurlarini olarak tanimlamaktadir."
    ),
    (
        "Iklim degisikliginin etkileri yalnizca sicaklik artisindan ibaret degildir. Kutuplardaki "
        "buzullarin erimesiyle birlikte deniz seviyesi yukselmekte, kiyi sehirleri risk altina "
        "girmektedir. Asiri yagis ve kuraklik gibi olaylarin sikligi artmakta, bicim degistiren "
        "tarim takvimleri gida guvenligini tehdit etmektedir. Mercan resiflerinin agarmasi, "
        "tatlisu kaynaklarinin azalmasi ve iklim gocunun yukselen riski bu tablonun diger "
        "kritik boyutlarini olusturmaktadir."
    ),
    (
        "Iklim degisikliginin toplumsal etkileri de son derece endise vericidir. Trovpikal "
        "ve kurakliga yatkin bolgelerde tahil verimi duserken, siddetli hava olaylari "
        "altyapi hasarlarini ve insani kayiplari artirmaktadir. Dusuk gelirli ulkeler ve "
        "savunmasiz topluluklar, emissyon miktarlariyla orantisiz bir sekilde bu etkilerden "
        "nasibini almaktadir. Iklim adaleti, bu esitsizligi taninmasi ve giderilmesini "
        "talep eden kuresel bir hareket olarak sivil toplum gundeminde yerini almaktadir."
    ),
    (
        "2015 yilinda imzalanan Paris Anlasmasi, kuresel sicaklik artisini sanayi oncesi "
        "doneme gore 1.5 derece ile sinirlama hedefini benimsemistir. Anlasmaya taraf 196 "
        "ulke, ulusal olarak belirlenmis katki taahhutleri (NDC) sunarak emisyon azaltim "
        "planlarini her bes yilda bir guncellemekle yukumludur. Ancak mevcut taahhutlerin "
        "toplami, 1.5 derece hedefini tuttirmaya yetmemektedir; bu acik, daha iddiali "
        "politikalara duyulan acil ihtiyaci gozler onune sermektedir."
    ),
    (
        "Cozum yolaklari arasinda yenilenebilir enerji yatirimlari, enerji verimliligi "
        "iyilestirmeleri, elektrikli ulasimin yayginlastirilmasi ve dogaya dayali cozumler "
        "one cikmaktadir. Ruzgar ve gunes enerjisi maliyetleri son on yilda dramatik bicimde "
        "dusmus, fosil yakitlarla rekabet edebilir hale gelmistir. Enerji depolama "
        "teknolojilerindeki gelismeler ve akilli sahekeler, yenilenebilir enerjinin "
        "surekliligini destekleyen kritik altyapi unsurlarini olusturmaktadir."
    ),
    (
        "Ormanlar ve sulak alanlar gibi dogal ekosistemler, atmosferden karbon emerek "
        "iklim degisikligiyle mucadelede onemli bir rol ustlenmektedir. Ormansizlasmanin "
        "onlenmesi ve bozulmus ekosistemlerin restore edilmesi, hem biyocesitliligi "
        "korumakta hem de karbon yutaklarini gucl endirmektedir. REDD+ gibi uluslararasi "
        "mekanizmalar, gelismekte olan ulkelerdeki orman koruma cabalarina mali destek "
        "saglamaktadir."
    ),
    (
        "Bireysel tuketim aliskanliklarinin yaninda sistemsel donusumler de zorunludur. "
        "Karbon fiyatlandirma mekanizmalari, yesil finansman araclari ve dongusel ekonomi "
        "yaklasimlari, dusuk karbonlu bir gelecege gecisin temel taslarini olusturmaktadir. "
        "Sanayi sektorundeki dekarbonizasyon, ozellikle celik, cimento ve kimya gibi "
        "yoğun emisyon üreten sektorlerde buyuk teknik ve ekonomik zorluklar icermekte; "
        "bu alanda hidrojen ve CCS (karbon yakalama ve depolama) teknolojileri umut verici "
        "alternatifler olarak one cikmaktadir."
    ),
    (
        "Turkiye, hem iklim degisikliginden etkilenme hem de azaltima katki acisinden "
        "kritik bir konumda yer almaktadir. Akdeniz havzasinin sicaklasma ve kuraklik "
        "tehdidiyle karsi karsiya kalan bir ulke olarak Turkiye, yenilenebilir enerji "
        "kapasite hedeflerini yukseltiyor ve ulusal katki taahhutlerini guncelliyor. "
        "Ancak kömüre bagimliligin azaltilmasi hem ekonomik hem de sosyal boyutlariyla "
        "kapsamli bir politika paketine ihtiyac duyulan karmasi k bir donusum surecini "
        "temsil etmektedir."
    ),
    (
        "Sonuc olarak iklim degisikligi, yalnizca bir cevre sorunu degil; ekonomik, "
        "siyasi, toplumsal ve etik boyutlari olan cok katmanli bir kiuresel kriz olarak "
        "degerlendirilmelidir. Bireylerin tuketim secimlerinden hukumetlerin enerji "
        "politikalarına, uluslarara si finansman mekanizmalarindan teknoloji transfer "
        "taahhutlerine kadar uzanan genis bir eylem yelpazesi gerekmektedir. Mevcut bilimsel "
        "uzlasi nettir: harekete gecmek icin zaman daralmiş, ama hala mevcut pencere aciktir."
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
        "belirgin sekilde yukselmistir. Sanayi oncesi donemdeki 280 ppm CO2 degerinden "
        "bugunki 420 ppm'in uzerindeki seviyeye erisim, son yarim milyon yilin en hizli "
        "degisimini temsil etmektedir."
    ),
    (
        "Hukumetlerarasi Iklim Degisikligi Paneli (IPCC) altinci degerlendirme raporu, "
        "kuresel ortalama sicakligin sanayi oncesi donemden bu yana yaklasik 1.1 derece "
        "Celsius arttigini ortaya koymustur. Mevcut emisyon politikalari surdugu takdirde "
        "yuzyilin sonunda 2 derece esiginin asilmasi yuksek olasilik olarak gorulmektedir. "
        "Rapor ek olarak okyanus asitlenmesini ve buzul erimesini iklim krizinin habercileri "
        "olarak kayit altina almaktadir."
    ),
    # Birebir kopya paragraf:
    (
        "Iklim degisikliginin etkileri yalnizca sicaklik artisindan ibaret degildir. Kutuplardaki "
        "buzullarin erimesiyle birlikte deniz seviyesi yukselmekte, kiyi sehirleri risk altina "
        "girmektedir. Asiri yagis ve kuraklik gibi olaylarin sikligi artmakta, bicim degistiren "
        "tarim takvimleri gida guvenligini tehdit etmektedir. Mercan resiflerinin agarmasi, "
        "tatlisu kaynaklarinin azalmasi ve iklim gocunun yukselen riski bu tablonun diger "
        "kritik boyutlarini olusturmaktadir."
    ),
    (
        "Iklim degisikliginin toplumsal sonuclari buyuk bir esitsizlik icermektedir. Dunyaya "
        "emisyonu en az katan ulkeler ve topluluklar, degisimin en sert etkilerine maruz "
        "kalmaktadir. Kuraklasma, taskim ve sicak dalgalari; dusuk gelirli bolgeler ile "
        "tarima bagli ekonomileri orantisiz bicimde zarara ugratmaktadir. Iklim adaleti "
        "tartismalari bu esitsizligi siyasi gundeme tasimaktadir."
    ),
    (
        "2015 yilinda imzalanan Paris Anlasmasi, kuresel sicaklik artisini sanayi oncesi "
        "doneme gore 1.5 derece ile sinirlama hedefini benimsemistir. Anlasmaya taraf 196 "
        "ulke, ulusal olarak belirlenmis katki taahhutleri sunarak emisyon azaltim "
        "planlarini her bes yilda bir yenilemekle yukumludur. Guncel hesaplamalara gore "
        "mevcut taahhutlerin toplami bu hedefi tutturmaya yetmemekte olup acigi kapatmak "
        "icin daha iddiali politikalara ihtiyac duyulmaktadir."
    ),
    (
        "Cozum yolaklari arasinda yenilenebilir enerji yatirimlari, enerji verimliligi "
        "calismalari, elektrikli ulasimin yayginlastirilmasi ve dogaya dayali cozumler "
        "one cikmaktadir. Ruzgar ve gunes enerjisi maliyetleri son on yilda dramatik bicimde "
        "dusmus, fosil yakitlarla rekabet edebilir hale gelmistir. Batarya teknolojileri "
        "ve akilli saebekeler yenilenebilir enerjinin surekiligini desteklemektedir."
    ),
    (
        "Ormanlar, sulak alanlar ve okyanuslar dogal karbon yutaklari olarak iklim "
        "dengesinin korunmasinda hayati rol oynar. Ormansizlasmanin onlenmesi ve bozulmus "
        "ekosistemlerin yenilenmesi hem karbon depolanmasini artirmakta hem de biyocesitliligi "
        "korumaktadir. Uluslararasi REDD+ mekanizmasi, orman muhafazasi icin gelismekte "
        "olan ulkelere mali destek saglamak amaciyla tasarlanmistir."
    ),
    (
        "Bireysel tuketim aliskanliklarinin yaninda sistemsel donusumler de zorunludur. "
        "Karbon fiyatlandirma mekanizmalari, yesil finansman araclari ve dongusel ekonomi "
        "yaklasimlari, dusuk karbonlu bir gelecege gecisin temel direklerini olusturmaktadir. "
        "Agir sanayide hidrojen kullanimi ve karbon yakalama-depolama teknolojileri, "
        "dekarbonizasyonu guc alanlarda umut vaat eden araclar arasindadir."
    ),
    (
        "Sonuc olarak iklim krizi; cevre, ekonomi, toplum ve etik boyutlariyla birlikte "
        "ele alinmasi gereken kapsamli bir meseledir. Bireysel adimlar degerli olmakla birlikte, "
        "sistemsel politika degisiklikleri olmadan yeterli olcekte donusum saglamak mumkun "
        "degildir. Bilim net bir mesaj vermektedir: emisyonlarin hizla azaltilmasi ve "
        "etkilere uyum saglanmasi icin her gecen yil kritik onem tasimaktadir."
    ),
]

# --- 8) Ortak kaynak (ayni IPCC/Paris referanslari, bagimsiz dil) ------

CLIMATE_COMMON = [
    (
        "Cocuklugumda yazlari serin gecen koyumde son birkac yildir klimasiz oturulamaz hale "
        "gelmesi, iklim degisikligini benim icin somut bir mesele yapti. Bu odevde konuyu "
        "akademik kaynaklara dayanarak incelemeye karar verdim. Hem bilimsel verileri hem de "
        "politika sureclerini anlamak, meseleyi yuzeysel bir cevre tartismasi olmaktan "
        "cikarmak adina buyuk onem tasimaktadir."
    ),
    (
        "Birlesmis Milletler bunyesindeki Hukumetlerarasi Iklim Degisikligi Paneli'nin "
        "yayimladigi son rapor, gezegenimizin sicakliginin sanayilesme oncesine kiyasla "
        "yaklasik bir derece artmis oldugunu vurguluyor. Rapora gore agresif bir azaltim "
        "olmadigi takdirde 2100 yili itibariyla artisin iki dereceyi gecmesi kuvvetle muhtemel. "
        "Rapor ayrica okyanus asitlenmesi ve biyolojik cesitlilik kayiplarini da iklim "
        "krizinin eglik eden boyutlari olarak ortaya koymaktadir."
    ),
    (
        "Iklim degisikliginin somut etkileri artik gozlemlenebilir hale gelmistir. Kutup "
        "buzullari hizla erirken, deniz seviyesindeki yukselis kiyi bolgelerini tehdit etmektedir. "
        "Tarim takvimleri bozulmus, asiri hava olaylari daha sik yasanir olmustur. Bu degisimler "
        "ozellikle dunyada en az karbon üreten duşük gelirli ülkeleri orantisiz bicimde "
        "etkilemekte; bu durum iklim adaleti tartismalarini gündeme getirmektedir."
    ),
    (
        "Pratikte ne yapildigi sorusuna gelince, 2015 Paris zirvesinde varilan uzlasi "
        "akilliminda canlanmaktadir. Burada belirlenen 1.5 derece hedefi, taraf devletlerin "
        "her bes senede bir yeni emisyon planlari aciklamasini gerektirmektedir. Ne yazik ki "
        "sunulan planlarin toplami su an itibariyla bu hedefi tutturmaya yetmemektedir. "
        "Bu acik, uluslararasi muzakerelerde daha iddiali taahhutlere olan ihtiyaci "
        "giderek daha acil bir sekilde gündeme tasimaktadir."
    ),
    (
        "Yenilenebilir enerji, buyuk umit vaat eden bir cozum yolagi olarak one cikmaktadir. "
        "Gunes ve ruzgar enerjisi maliyetlerinin son on yilda dramatik sekilde dusmesi, "
        "bu kaynaklari ekonomik olarak cazip kilmistir. Enerji depolama teknolojileri "
        "ve akilli saebekeler de yenilenebilir enerjinin guce girmesini hizlandirmaktadir. "
        "Bununla birlikte buyuk olcekli enerji donusumu; planlama, altyapi yatirimi ve "
        "yeni yetkinliklerin kazandirilmasini gerektiren uzun soluklu bir sureci kapsamaktadir."
    ),
    (
        "Bireysel olarak ulasim ve tuketim tercihlerimi gozden gecirdigimde, et tuketimini "
        "haftada bir-iki gune indirmenin ve toplu tasimaya yonelmenin karbon ayak izine "
        "anlamli katkisi oldugunu fark ettim. Yine de bunlarin sadece basit baslangic "
        "adimlari oldugu ortadadir. Asil donusumun sistemsel politikalar araciligiyla "
        "gerceklesmesi gerektigini anlamak, bireysel aktivismin sinirlarini kabul etmek "
        "ve daha buyuk yapisal degisimleri destekleme sorumlulugunu ustlenmek demektir."
    ),
    (
        "Asil belirleyici olan, hukumetlerin enerji altyapisini donusturmesidir. Turkiye'de "
        "guneslenme suresi ve ruzgar potansiyeli yuksek olmasina ragmen kurulu kapasitenin "
        "hala buyuk kismini fosil kaynaklar olusturmaktadir. Bu denkleme tesvik politikalari "
        "ile yon vermek mumkundur. Komur santrallerinin kapatilmasi; istihdam, enerji guvenligi "
        "ve bolgesel kalkinma gibi konularda dikkatli bir gecis yonetimi gerektirmektedir."
    ),
    (
        "Iklim finansmani, kuzey-guney gerginliginin en belirgin tezahur ettigi alanlardan "
        "biridir. Zengin ulkelerin 2020'ye kadar yilda 100 milyar dolar saglamayi taahhut "
        "etmesi ancak bu rakama ulasilamamasi, muzakerelerdeki guven bunalimini derinlestirmistir. "
        "Yeşil Iklim Fonu ve benzeri mekanizmalarin guclendirilmesi; hem azaltim hem de "
        "uyum kapasitesi kisitli ulkeler icin hayati onem tasimaktadir."
    ),
    (
        "Sonuc olarak iklim sorununu cozmek hem bireysel farkindalik hem de kolektif politika "
        "iradesi gerektiren cok katmanli bir meseledir. Akademik literaturun isaret ettigi "
        "yon bellidir; geriye sadece uygulamak kalmaktadir. Bilimsel arastirmalara guvenmek, "
        "politika yapicilardan hesap sormak ve kisisel tercihlerimizde bilinclice davranmak; "
        "bu krizle bas etmenin her bireyin erisebilecegi uc somut boyutunu olusturmaktadir."
    ),
]

# === KONU 4: ALGORITMA (akraba ama bagimsiz) ===========================

ALGO_TEXT = [
    (
        "Algoritma, belirli bir problemi cozmek veya bir gorevi yerine getirmek icin tasarlanmis "
        "adim adim talimatlar dizisidir. Iyi bir algoritmanin tasarimi, problemin dogru "
        "analizinden ve uygun veri modelinin secilmesinden gecer. Bir algoritmanin dogru, "
        "verimli ve anlasili olmasi; yazilim kalitesinin temel gostergelerinden sayilmaktadir. "
        "Algoritma tasarimi, teorik bilgisayar bilimi ile muhendislik pratigin kesistigi "
        "en onemli alanlarin basinda gelmektedir."
    ),
    (
        "Siralama algoritmalari, bilgisayar biliminin en cok calisilmis konularindan biridir. "
        "Kabarcik siralama egitim amacli ogretilse de buyuk veri setlerinde verimsizdir. "
        "Pratikte hizli siralama (quicksort) ve birlestirme siralamasi (mergesort) tercih edilir; "
        "Python'un yerlesik fonksiyonlari ise Timsort algoritmasini kullanmaktadir. "
        "Quicksort ortalamada O(n log n) karmasiklik sunarken en kotu durumda O(n^2)'ye dusar; "
        "mergesort ise garantili O(n log n) ile istikrara kavusur. Karsiliksiz siralama "
        "algoritmalarinin teorik alt siniri O(n log n) olarak kanitlanmistir."
    ),
    (
        "Arama algoritmalari arasinda en bilineni ikili aramadir. Sirali bir koleksiyon uzerinde "
        "calisarak hedefi her adimda yari yariya daraltir ve logaritmik zaman karmasikligi sunar. "
        "Sirali olmayan veri setlerinde ise dogrusal arama disinda secenek azdir. Hash tablosu "
        "tabanli arama O(1) ortalama karmasiklik sunsa da ek bellek gerektirir ve hash "
        "carpismalarinin yonetimini zorunlu kilar. Ternary search ve interpolasyon aramasi "
        "ozel durumlarda ikili aramaya alternatif olarak degerlendirilmektedir."
    ),
    (
        "Bolum ve fethet (divide and conquer) paradigmasi, buyuk problemleri birbirinden "
        "bagimsiz alt problemlere bolup her birini ayri cozdukten sonra sonuclari birlestirme "
        "ilkesine dayanir. Mergesort, quicksort ve Strassen matris carpimi bu yaklasimin "
        "klasik ornekleridir. Ozyineleme agaci analizi ve usta teoremi (master theorem), "
        "bu tur algoritmalarin karmasikligini hesaplamak icin kullanilan temel araclardir."
    ),
    (
        "Dinamik programlama, ayni alt problemlerin birden fazla kez cozulmesini onleyen "
        "guclu bir tekniktir. Fibonacci dizisi, sirt cantasi ve en uzun ortak alt dizi gibi "
        "klasik problemler bu yaklasimla verimli sekilde cozulmektedir. Ozyinelemeli formul "
        "ile not alma (memoization) birlestirildiginde ustel zaman polinom zamana inebilmektedir. "
        "Tabanlama (tabulation) ise alt problem sonuclarini tablo bicimde asagidan yukari "
        "hesaplayarak benzer kazanimlari elde eder. Hangi alt problemlerin cakistigini ve "
        "optimal alt yapi ozelliginin gecerli olup olmadigini belirlemek, DP uygulanabilirliginin "
        "on kosuludur."
    ),
    (
        "Acgozlu (greedy) algoritmalar her adimda yerel optimumu secerek nihai bir cozum "
        "uretmeye calisirlar. Kruskal ve Prim algoritmalari minimum kapsayan agac problemini, "
        "Dijkstra algoritmasi ise tek kaynakli en kisa yol problemini cozer. Acgozlu yaklasim "
        "her problemde optimal sonuc vermez; dolayisiyla acgozlu secimin global optimuma "
        "ulastirdiginin ispat edilmesi gerekir. Hufman kodlama, acgozlu stratejinin garantili "
        "optimal sonuc verdigi onemli bir ornektir."
    ),
    (
        "Geri izleme (backtracking), olasi cozum uzayini sistematik olarak tarayan ve gecersiz "
        "dallari erken budayan bir arama stratejisidir. N-vezir, Sudoku cozme ve Hamilton "
        "dongusu gibi problemler bu yaklasimla ele alinmaktadir. Dal ve sinir (branch and bound) "
        "ise optimizasyon problemlerinde alt sinir hesaplayarak gereksiz dallari eler. "
        "Her iki yontem de en kotu durumda ustel zaman alabilir; ancak iyi sezgisellerle "
        "(heuristic) pratikte kabul edilebilir surelerde calisabilirler."
    ),
    (
        "Algoritmik karmasiklik analizi, akademik bir egzersiz olmaktan cok pratik bir "
        "zorunluluktur. Yuksek olcekteki sistemlerde kotu secimlerin maliyeti hizla katlanir. "
        "Bu nedenle yazilim muhendislerinin Big-O notasyonunu sezgisel olarak ic dunyalarinda "
        "tasimasi beklenmektedir. Amortize analiz, tekrarlanan islemler uzerinden ortalama "
        "maliyeti degerlendirir; dinamik dizi buyutme ve union-find veri yapilari bu analizin "
        "cok bilinen uygulama ornekleridir."
    ),
    (
        "Algoritma bilgisi, soyut bir akademik egzersiz olmaktan cikarak gunluk yazilim "
        "gelistirmenin ayrismaz bir parcasi haline gelmistir. Buyuk teknoloji sirketlerinin "
        "mulakat surecleri, adaylarin algoritma ve veri yapilari yetkinligini oncelikli olarak "
        "olcmektedir. Daha da onemlisi, dogru algoritma secimi; enerji tuketimi, kullanici "
        "deneyimi ve sistem olceklenmesi uzerinde dogrudan etkilidir. Bu nedenle teorik temelleri "
        "saglam olan bir yazilimcinin, pratik katkisi da orantili sekilde buyumektedir."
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

"""Generate 3 sample Turkish homework .docx files for testing the plagiarism detection pipeline.

Creates:
  1. yapay_zeka_original.docx  – Original essay on AI (by "Ahmet Yılmaz")
  2. yapay_zeka_kopya.docx     – Heavily plagiarised version (by "Mehmet Demir")
  3. veri_yapilari.docx        – Unrelated essay on Data Structures (by "Ayşe Kaya")
"""

from docx import Document
from docx.shared import Pt
from pathlib import Path

OUT = Path(__file__).resolve().parent

# ── Helper ──────────────────────────────────────────────────────────

def write_docx(filename: str, title: str, student: str, paragraphs: list[str]) -> None:
    doc = Document()
    style = doc.styles["Normal"]
    font = style.font
    font.name = "Calibri"
    font.size = Pt(12)

    h = doc.add_heading(title, level=1)
    p = doc.add_paragraph(f"Hazırlayan: {student}")
    p.style = doc.styles["Normal"]
    for para in paragraphs:
        doc.add_paragraph(para)
    doc.save(str(OUT / filename))
    print(f"  - {filename}")

# ── Original / Clean texts ──────────────────────────────────────────

AI_TEXT = [
    (
        "Yapay zeka (AI), makinelerin insan benzeri bilişsel yetenekler sergilemesini "
        "sağlayan bir bilgisayar bilimi dalıdır. Günümüzde sağlık, finans, eğitim ve "
        "ulaşım gibi birçok sektörde yapay zeka uygulamaları yaygın olarak kullanılmaktadır."
    ),
    (
        "Yapay zekanın en önemli alt dallarından biri makine öğrenmesidir. Makine öğrenmesi, "
        "algoritmaların verilerden öğrenerek tahminler yapmasını veya kararlar almasını sağlar. "
        "Denetimli öğrenme, denetimsiz öğrenme ve pekiştirmeli öğrenme olmak üzere üç ana "
        "kategoriye ayrılır."
    ),
    (
        "Derin öğrenme, çok katmanlı yapay sinir ağları kullanarak karmaşık problemleri çözmeyi "
        "amaçlayan bir makine öğrenmesi yöntemidir. Görüntü tanıma, doğal dil işleme ve ses "
        "tanıma gibi alanlarda çığır açıcı başarılar elde edilmiştir. Özellikle evrişimli sinir "
        "ağları (CNN) görüntü işleme görevlerinde, tekrarlayan sinir ağları (RNN) ve transformer "
        "mimarileri ise dil işleme görevlerinde üstün performans göstermektedir."
    ),
    (
        "Doğal dil işleme (NLP), bilgisayarların insan dilini anlamasını, yorumlamasını ve "
        "üretmesini sağlayan bir yapay zeka alanıdır. Büyük dil modelleri (LLM) sayesinde "
        "metin çevirisi, özetleme, soru cevaplama ve metin üretimi gibi görevlerde insan "
        "seviyesine yakın performans elde edilmektedir."
    ),
    (
        "Yapay zeka teknolojilerinin yaygınlaşması beraberinde önemli etik sorunları da "
        "getirmektedir. Veri gizliliği, algoritmik önyargı, iş gücü piyasasına etkileri "
        "ve otonom silah sistemleri gibi konular, yapay zeka etiğinin temel tartışma "
        "başlıklarını oluşturmaktadır. Avrupa Birliği'nin AI Act düzenlemesi, bu alandaki "
        "ilk kapsamlı yasal çerçeve olarak dikkat çekmektedir."
    ),
    (
        "Sonuç olarak, yapay zeka insanlığın karşı karşıya olduğu en dönüştürücü teknolojilerden "
        "biridir. Bu teknolojinin faydalarını maksimize ederken risklerini minimize etmek için "
        "disiplinler arası iş birliği, şeffaf yönetişim mekanizmaları ve sürekli eğitim "
        "büyük önem taşımaktadır."
    ),
]

# ── Plagiarised version (same structure, same sentences, some word swaps) ──

AI_COPY = [
    (
        "Yapay zeka, makinelerin insana benzer bilişsel kabiliyetler göstermesini "
        "mümkün kılan bir bilgisayar bilimi alanıdır. Bugün sağlık, finans, eğitim ve "
        "ulaşım gibi pek çok sektörde yapay zeka uygulamaları yoğun biçimde kullanılmaktadır."
    ),
    (
        "Yapay zekanın en kritik alt alanlarından biri makine öğrenmesidir. Makine öğrenmesi, "
        "algoritmaların veri setlerinden öğrenerek çıkarımlar yapmasını ve kararlar almasını "
        "sağlar. Denetimli öğrenme, denetimsiz öğrenme ve pekiştirmeli öğrenme şeklinde üç "
        "ana kategoriye ayrılır."
    ),
    (
        "Derin öğrenme, çok katmanlı yapay sinir ağları kullanarak karmaşık problemleri çözmeyi "
        "amaçlayan bir makine öğrenmesi yöntemidir. Görüntü tanıma, doğal dil işleme ve ses "
        "tanıma gibi alanlarda çığır açıcı başarılar elde edilmiştir. Özellikle evrişimli sinir "
        "ağları (CNN) görüntü işleme görevlerinde, tekrarlayan sinir ağları (RNN) ve transformer "
        "mimarileri ise dil işleme görevlerinde üstün performans göstermektedir."
    ),
    #   ^^^ identical paragraph – deliberately kept the same
    (
        "Doğal dil işleme, bilgisayarların insan dilini kavramasını, yorumlamasını ve "
        "üretmesini amaçlayan bir yapay zeka disiplinidir. Büyük dil modelleri sayesinde "
        "metin çevirisi, özetleme, soru cevaplama ve metin üretimi gibi görevlerde insan "
        "düzeyine yakın başarı elde edilmektedir."
    ),
    (
        "Yapay zeka teknolojilerinin yaygınlaşmasıyla birlikte önemli etik sorunlar da "
        "ortaya çıkmaktadır. Veri mahremiyeti, algoritmik ayrımcılık, istihdam üzerindeki "
        "etkiler ve otonom silah sistemleri yapay zeka etiğinin ana tartışma konularını "
        "oluşturmaktadır. Avrupa Birliği'nin AI Act düzenlemesi bu alandaki ilk kapsamlı "
        "yasal çerçeve olarak öne çıkmaktadır."
    ),
    (
        "Sonuç olarak yapay zeka, insanlığın yüzleştiği en dönüştürücü teknolojilerden biri "
        "olarak değerlendirilmektedir. Bu teknolojinin avantajlarını en üst düzeye çıkarırken "
        "tehlikelerini asgariye indirmek için disiplinler arası iş birliği, şeffaf yönetişim "
        "mekanizmaları ve sürekli eğitim büyük önem arz etmektedir."
    ),
]

# ── Unrelated text (negative control) ───────────────────────────────

DS_TEXT = [
    (
        "Veri yapıları, bilgisayar biliminde verilerin organize edilmesi ve depolanması "
        "için kullanılan yapılardır. Doğru veri yapısının seçimi, bir programın performansını "
        "doğrudan etkiler. Temel veri yapıları arasında diziler, bağlı listeler, yığınlar, "
        "kuyruklar, ağaçlar ve çizgeler bulunur."
    ),
    (
        "Zaman ve mekan karmaşıklığı, bir algoritmanın ne kadar verimli olduğunu ölçmek "
        "için kullanılan iki önemli metriktir. Büyük O notasyonu, en kötü durum senaryosunda "
        "algoritmanın performansını ifade eder. Örneğin ikili arama algoritması O(log n) "
        "karmaşıklığa sahipken, doğrusal arama O(n) karmaşıklığa sahiptir."
    ),
    (
        "Bağlı listeler, her düğümün bir veri alanı ve bir sonraki düğüme işaret eden bir "
        "referans içerdiği dinamik veri yapılarıdır. Tek yönlü, çift yönlü ve dairesel "
        "bağlı listeler olmak üzere farklı türleri bulunur."
    ),
    (
        "Yığın (stack), LIFO (Son Giren İlk Çıkar) prensibiyle çalışan bir veri yapısıdır. "
        "Push ve pop işlemleri ile eleman eklenip çıkarılır. Fonksiyon çağrıları, geri alma "
        "işlemleri ve parantez eşleştirme gibi birçok uygulamada kullanılır."
    ),
    (
        "Kuyruk (queue), FIFO (İlk Giren İlk Çıkar) prensibiyle çalışır. Enqueue ve dequeue "
        "işlemleri ile yönetilir. İşletim sistemlerindeki süreç sıralaması, yazıcı kuyruğu "
        "ve ağ paket yönetimi gibi alanlarda yaygın olarak kullanılmaktadır."
    ),
    (
        "Ağaçlar, hiyerarşik veri organizasyonu sağlayan doğrusal olmayan veri yapılarıdır. "
        "İkili arama ağaçları (BST), AVL ağaçları, kırmızı-siyah ağaçlar ve B-ağaçları "
        "en sık kullanılan ağaç türleri arasındadır. Dengeli ağaçlar O(log n) arama, "
        "ekleme ve silme karmaşıklığı sunar."
    ),
    (
        "Çizgeler, düğümler ve bu düğümleri birleştiren kenarlardan oluşan güçlü veri "
        "yapılarıdır. Yönlü ve yönsüz çizgelerin yanı sıra ağırlıklı çizgeler de sıkça "
        "kullanılır. GPS navigasyonu, sosyal ağ analizi ve ağ akış problemleri çizge "
        "teorisinin pratik uygulama alanlarıdır."
    ),
]

# ── Generate ────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("Ornek odev dosyalari olusturuluyor...\n")
    write_docx("yapay_zeka_original.docx", "Yapay Zeka ve Guncel Uygulamalari", "Ahmet Yilmaz", AI_TEXT)
    write_docx("yapay_zeka_kopya.docx",    "Yapay Zeka ve Modern Kullanim Alanlari", "Mehmet Demir", AI_COPY)
    write_docx("veri_yapilari.docx",       "Veri Yapilari ve Algoritma Analizine Giris", "Ayse Kaya", DS_TEXT)
    print(f"\n{len(list(OUT.glob('*.docx')))} dosya '{OUT.name}/' altina yazildi.")

from flask import Flask, render_template, request, redirect, session
import pyodbc
import os
import pdfplumber
from werkzeug.utils import secure_filename

# --- YAPAY ZEKA (MAKİNE ÖĞRENMESİ) KÜTÜPHANELERİ ---
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

app = Flask(__name__)

app.config['UPLOAD_FOLDER'] = 'cv_deposu'
app.secret_key = 'cihangirkpln0704!*' 

# --- VERİTABANI BAĞLANTI KISMI ---
def veritabanina_baglan():
    baglanti_cumlesi = (
        "Driver={ODBC Driver 17 for SQL Server};"
        "Server=localhost;"
        "Database=KariyerPlatformuDB;"
        "Trusted_Connection=yes;"
    )
    return pyodbc.connect(baglanti_cumlesi)

# --- PDF OKUMA FONKSİYONU ---
def pdf_icindeki_yazilari_al(pdf_yolu):
    tum_metin = ""
    try:
        with pdfplumber.open(pdf_yolu) as pdf_dosyasi: # with bellek sızıntısını onlemek icin.
            for sayfa in pdf_dosyasi.pages:
                sayfa_yazisi = sayfa.extract_text() # --sayfadakai tam ham metni cekilir extract text ile.
                if sayfa_yazisi is not None:
                    tum_metin += sayfa_yazisi
        
        # Tf-idf nin daha verimli calismasi icin veri onislemesi kismi:
        temiz_metin = " ".join(tum_metin.lower().split())
        return temiz_metin
    except Exception as hata:
        print("PDF okurken bir hata cikti!:", hata)
        return ""


# --- GERÇEK YAPAY ZEKA (ML) EŞLEŞTİRME BEYNİ ---
def yapay_zeka_ile_eslestir(ilan_tam_metni, aday_tam_metni):
    # Eğer metinlerden biri boşsa direkt %0 dön
    if not ilan_tam_metni or not aday_tam_metni:
        return 0

    # TF-IDF algoritması listelerle çalışır
    metin_havuzu = [ilan_tam_metni.lower(), aday_tam_metni.lower()]

    try:
        # TF-IDF Vektörizasyonu (Hangi kelimenin daha değerli olduğunu YZ kendi bulur)
        vektorizer = TfidfVectorizer(stop_words='english') # İngilizce 'and, or, is' gibi çöpleri otomatik eler
        tf_idf_matrisi = vektorizer.fit_transform(metin_havuzu)

        # Kosinüs Benzerliği (İki dev metnin anlamsal açısını karşılaştırır)
        benzerlik_skoru = cosine_similarity(tf_idf_matrisi[0:1], tf_idf_matrisi[1:2])
        
        yuzde_uyum = int(benzerlik_skoru[0][0] * 100)
        return yuzde_uyum
    except:
        return 0

# --- SAYFA YÖNLENDİRMELERİ ---
@app.route('/')
def ana_sayfa():
    return render_template('anasayfa.html')

@app.route('/giris', methods=['GET', 'POST'])
def giris_yap():
    if request.method == 'POST':
        mail = request.form['eposta']
        sifre = request.form['sifre']
        kim_giriyor = request.form['giris_turu']
        
        db = veritabanina_baglan()
        imlec = db.cursor()
        
        if kim_giriyor == 'sirket':
            imlec.execute("SELECT * FROM Sirketler WHERE Eposta = ? AND Sifre = ?", (mail, sifre)) #parametrik sorgu!
            sonuc = imlec.fetchone() # fetchone eslesen bir kayit bulursa onu tuple olarak getiriyor!
            if sonuc:
                session['kullanici_id'] = sonuc[0]
                session['tur'] = 'sirket'
                return redirect('/sirket-panel')
        
        elif kim_giriyor == 'aday':
            imlec.execute("SELECT * FROM Adaylar WHERE Eposta = ? AND Sifre = ?", (mail, sifre))
            sonuc = imlec.fetchone()
            if sonuc:
                session['kullanici_id'] = sonuc[0]
                session['tur'] = 'aday'
                return redirect('/aday-panel')
        
        db.close()
        return render_template('giris.html')
    
    return render_template('giris.html')

@app.route('/cv-yukle', methods=['POST'])
def cv_gonder():
    if 'tur' in session and session['tur'] == 'aday':
        try:
            gelen_dosya = request.files['cv_dosyasi']
            
            if gelen_dosya.filename == '':
                return "Dosya seçmediniz!"
            
            o_anki_aday = session['kullanici_id']
            dosya_adi = secure_filename(gelen_dosya.filename) # kullanıcının gönderdiği dosya adını temizler, zararlı karakterleri kaldırır.
            yeni_isim = f"aday_{o_anki_aday}_{dosya_adi}"
            
            yol = os.path.join(app.config['UPLOAD_FOLDER'], yeni_isim)
            gelen_dosya.save(yol)
            
            okunan_tam_metin = pdf_icindeki_yazilari_al(yol)
            
            # Güvenlik önlemi: Metin çok uzunsa SQL patlamasın diye ilk 3000 karakterini alıyorum.
            kaydedilecek_metin = okunan_tam_metin[:3000] 
            
            if kaydedilecek_metin == "":
                kaydedilecek_metin = "PDF okunamadı veya boş."

            db = veritabanina_baglan()
            imlec = db.cursor()
            sql_komutu = "UPDATE Adaylar SET CVDosyaYolu = ?, AyiklananYetenekler = ? WHERE AdayID = ?"
            imlec.execute(sql_komutu, (yeni_isim, kaydedilecek_metin, o_anki_aday))
            db.commit()  # degisikliklerin kalıcı olması icin
            db.close()
            
            return redirect('/aday-panel')
        except Exception as hata_mesaji:
            return "Bir hata oluştu: " + str(hata_mesaji)
            
    return redirect('/giris')

@app.route('/aday-panel')
def aday_panel():
    if 'tur' in session and session['tur'] == 'aday':
        return render_template('aday_panel.html')
    return redirect('/giris')

@app.route('/sirket-panel')
def sirket_panel():
    if 'tur' in session and session['tur'] == 'sirket':
        sirket_id = session['kullanici_id']
        db = veritabanina_baglan()
        imlec = db.cursor()
        imlec.execute("SELECT IlanID, Baslik FROM Ilanlar WHERE SirketID = ?", (sirket_id,))
        sirketin_ilanlari = imlec.fetchall()
        db.close()
        return render_template('sirket_panel.html', ilanlar=sirketin_ilanlari)
    return redirect('/giris')

@app.route('/cikis')
def cikis_yap():
    session.clear()
    return redirect('/')

@app.route('/sirket-kayit', methods=['GET', 'POST'])
def sirket_kayit_ol():
    if request.method == 'POST':
        try:
            db = veritabanina_baglan()
            imlec = db.cursor()
            
            sirket_adi = request.form['sirket_adi']
            sirket_eposta = request.form['sirket_eposta']
            sirket_sifre = request.form['sirket_sifre']
            sirket_sektor = request.form['sirket_sektor']
    
            sql_komutu = "INSERT INTO Sirketler (SirketAdi, Eposta, Sifre, Sektor) VALUES (?, ?, ?, ?)"
            #- ? işaretleri sayesinde dışarıdan gelen veriler çalıştırılabilir kod olarak değil, sadece 'metin' olarak algılanır.
            imlec.execute(sql_komutu, (sirket_adi, sirket_eposta, sirket_sifre, sirket_sektor))
            
            db.commit()
            db.close()
            return redirect('/giris')
        except Exception as hata:
            return "Şirket kaydı sırasında hata oluştu!: " + str(hata)
    else:
        return render_template('sirket_kayit.html')

@app.route('/aday-kayit', methods=['GET', 'POST'])
def aday_kayit_ol():
    if request.method == 'POST':
        try:
            db = veritabanina_baglan()
            imlec = db.cursor()
            
            aday_ad = request.form['aday_ad']
            aday_eposta = request.form['aday_eposta']
            aday_sifre = request.form['aday_sifre']
            aday_telefon = request.form['aday_telefon']
            
            sql_komutu = "INSERT INTO Adaylar (AdSoyad, Eposta, Sifre, Telefon) VALUES (?, ?, ?, ?)"
            imlec.execute(sql_komutu, (aday_ad, aday_eposta, aday_sifre, aday_telefon))
            
            db.commit()
            db.close()
            return redirect('/giris')
        except Exception as hata:
            return "Aday kaydi sirasinda hata olustu!: " + str(hata)
    else:
        return render_template('aday_kayit.html')

@app.route('/ilan-ekle', methods=['POST'])
def ilan_yayinla():
    if 'tur' in session and session['tur'] == 'sirket':
        try:
            baslik = request.form['baslik']
            aciklama = request.form['aciklama']
            nitelikler = request.form['nitelikler']
            sirket_id = session['kullanici_id'] 
            
            db = veritabanina_baglan()
            imlec = db.cursor()
            sql_komutu = "INSERT INTO Ilanlar (SirketID, Baslik, Aciklama, ArananOzellikler) VALUES (?, ?, ?, ?)"
            imlec.execute(sql_komutu, (sirket_id, baslik, aciklama, nitelikler))
            db.commit()
            db.close()
            return redirect('/sirket-panel')
        except Exception as hata:
            return "İlan eklenirken bir hata oluştu: " + str(hata)
    return redirect('/giris')


@app.route('/akilli-aday-bul/<int:ilan_id>')
def akilli_aday_bul(ilan_id):
    db = veritabanina_baglan()
    imlec = db.cursor()

    # 1. İlanı ve içeriğini çekiyoruz
    imlec.execute("SELECT Baslik,+ ' ' + ArananOzellikler FROM Ilanlar WHERE IlanID = ?", (ilan_id,))
    ilan = imlec.fetchone()
    
    if not ilan:
        return "İlan bulunamadı!"
        
    ilan_baslik = ilan[0]
    ilan_metni = ilan[1] if ilan[1] else ""

    # 2. Tüm adayları ve İLETİŞİM BİLGİLERİNİ çekiyoruz
    # 0:AdSoyad, 1:Eposta, 2:Telefon, 3:Yetenekler, 4:DosyaYolu
    imlec.execute("SELECT AdSoyad, Eposta, Telefon, AyiklananYetenekler, CVDosyaYolu FROM Adaylar")
    adaylar = imlec.fetchall()

    if not adaylar:
        return "Sistemde aday bulunamadı!"

    # Önce listemizi sadece İş İlanı metni ile başlatıyoruz.
    # Çünkü TF-IDF motoru referans olarak 0. indeksteki veriyi alacak
    metinler = [ilan_metni]

    for aday in adaylar:
        cv_metni = aday[3] 
        # Eğer adayın yetenek kısmı veritabanında boşsa (NULL/None gelmişse),
        # Yapay Zeka motorunun çökmemesi için onu boş bir metne ("") çeviriyoruz.
        if cv_metni is None: 
            cv_metni = ""
            
        metinler.append(cv_metni)    
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    
    vectorizer = TfidfVectorizer(stop_words='english')
    tfidf_matrix = vectorizer.fit_transform(metinler)
    benzerlikler = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:]).flatten()

    # 4. Sonuçları Sözlük (Dictionary) Haline Getirme
    sonuclar = []
    for i in range(len(adaylar)):
        skor = round(benzerlikler[i] * 100, 1)
        if skor > 0: 
            sonuclar.append({
                'ad': adaylar[i][0] if adaylar[i][0] else "İsimsiz Aday",
                'eposta': adaylar[i][1] if adaylar[i][1] else "E-posta Bulunmuyor",
                'telefon': adaylar[i][2] if adaylar[i][2] else "Telefon Bulunmuyor",
                'yetenekler': adaylar[i][3] if adaylar[i][3] else "Yetenek verisi yok",
                'cv_dosya': adaylar[i][4] if adaylar[i][4] else "Dosya Yok",
                'skor': skor
            })

    # En yüksek skora göre sırala ve ilk 10'u al
    sonuclar.sort(key=lambda x: x['skor'], reverse=True)
    en_iyi_adaylar = sonuclar[:10]

    db.close()
    
    # Eşleşen adaylar sayfasına verileri gönderiyoruz
    return render_template('eslesen_adaylar.html', ilan_baslik=ilan_baslik, eslesmeler=en_iyi_adaylar)
if __name__ == '__main__':
    print("----------------------------------------")
    print("Gerçek NLP Yapay Zeka Destekli Sistem Baslatiliyor...")
    print("----------------------------------------")
    app.run(debug=True)
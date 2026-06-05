from flask import Flask, flash, render_template, request, redirect, session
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


import re

def metin_temizle_gelismis(metin):
    if not metin: return ""
    # Küçük harfe çevir
    metin = metin.lower()
    # Sayıları ve özel karakterleri temizle (sadece harfler kalsın)
    metin = re.sub(r'[^a-z\s]', ' ', metin)
    # Gereksiz boşlukları temizle
    metin = " ".join(metin.split())
    return metin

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
                sayfa_yazisi = sayfa.extract_text() # --sayfadaki tam ham metni cekilir extract text ile.
                if sayfa_yazisi is not None:
                    tum_metin += sayfa_yazisi
        
        # Tf-idf nin daha verimli calismasi icin veri onislemesi kismi:
        temiz_metin = " ".join(tum_metin.lower().split())
        return temiz_metin
    except Exception as hata:
        print("PDF okurken bir hata cikti!:", hata)
        return ""

def merkezi_skor_hesapla(ilan_baslik, ilan_nitelikler, ilan_aciklama, aday_metni):
    if not aday_metni: return 0
    
    # Başlık ve Nitelikleri 10 katına çıkarıyoruz
    ilan_full = (metin_temizle_gelismis(ilan_baslik) + " ") * 10 + \
                (metin_temizle_gelismis(ilan_nitelikler) + " ") * 10 + \
                metin_temizle_gelismis(ilan_aciklama)
    
    aday_full = metin_temizle_gelismis(aday_metni)
    
    vectorizer = TfidfVectorizer(stop_words='english', ngram_range=(1, 3), sublinear_tf=True)
    tfidf_matrix = vectorizer.fit_transform([ilan_full, aday_full])
    
    ham_skor = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
    
    if ham_skor > 0:
        skor = (ham_skor ** 0.22) * 100 + 15
        return round(min(skor, 98.7), 1)
    return 0

def yapay_zeka_ile_eslestir(ilan_tam_metni, aday_tam_metni):
    if not ilan_tam_metni or not aday_tam_metni:
        return 0

    ilan_temiz = metin_temizle_gelismis(ilan_tam_metni)
    aday_temiz = metin_temizle_gelismis(aday_tam_metni)

    metin_havuzu = [ilan_temiz, aday_temiz]

    try:
        # 2. KISIM: TF-IDF Ayarlarını Güçlendiriyoruz
        vectorizer = TfidfVectorizer(
            stop_words='english', 
            ngram_range=(1, 2),  # ikili kalıpları yakalar
            sublinear_tf=True, # Terim frekansını logaritmik ölçekler (Skoru dengeler)
        )
        
        tf_idf_matrisi = vectorizer.fit_transform(metin_havuzu)

        # 3. KISIM: Benzerlik Ölçümü
        benzerlik_skoru = cosine_similarity(tf_idf_matrisi[0:1], tf_idf_matrisi[1:2])
        
        # Skoru 100 üzerinden döndür
        ham_skor = benzerlik_skoru[0][0]
        yuzde_uyum = int((ham_skor ** 0.5) * 100)
        return yuzde_uyum
    except Exception as e:
        print("AI Hatası:", e)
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

@app.route('/cv-yukle', methods=['GET', 'POST'])
def cv_gonder():
    if 'tur' in session and session['tur'] == 'aday':
        if request.method == 'POST':
            gelen = request.files.get('cv_dosyasi')
            if gelen and gelen.filename != '':
                o_anki_aday = session['kullanici_id']
                dosya_adi = secure_filename(gelen.filename)
                yeni_isim = f"aday_{o_anki_aday}_{dosya_adi}"
                yol = os.path.join(app.config['UPLOAD_FOLDER'], yeni_isim)
                gelen.save(yol)
                metin = pdf_icindeki_yazilari_al(yol)[:3000]
                
                db = veritabanina_baglan()
                imlec = db.cursor()
                imlec.execute("UPDATE Adaylar SET CvDosyaYolu = ?, AyiklananYetenekler = ? WHERE AdayID = ?", 
                              (yeni_isim, metin, o_anki_aday))
                db.commit()
                db.close()
                flash("CV Başarıyla Analiz Edildi!", "success")
                return redirect('/aday-panel')
        return render_template('cv_yukle.html')
    return redirect('/giris')

@app.route('/aday-panel')
def aday_panel():
    if 'tur' in session and session['tur'] == 'aday':
        aday_id = session['kullanici_id']
        db = veritabanina_baglan()
        imlec = db.cursor()

        # Bölüm 1: Tüm İlanları Listele
        imlec.execute("SELECT IlanID, Baslik FROM Ilanlar")
        ilanlar = imlec.fetchall()

        # Bölüm 2: Sadece bu adayın başvurularını çekiyoruz.
        sorgu = """
            SELECT i.Baslik, b.UyumSkoru, b.Durum, i.IlanID 
            FROM Basvurular b
            JOIN Ilanlar i ON b.IlanID = i.IlanID
            WHERE b.AdayID = ?
        """
        imlec.execute(sorgu, (aday_id,))
        basvurularim = imlec.fetchall()

        # Bölüm 3: Bildirimleri çek
        bildirim_sorgusu = "SELECT Mesaj, Tarih FROM Bildirimler WHERE AdayID = ? ORDER BY Tarih DESC"
        imlec.execute(bildirim_sorgusu, (aday_id,))
        bildirimler = imlec.fetchall()
        
        db.close()

        return render_template('aday_panel.html', 
                               tum_ilanlar=ilanlar, 
                               basvurularim=basvurularim, 
                               bildirimler=bildirimler)
    
    return redirect('/giris')

@app.route('/sirket-panel')
def sirket_panel():
    if 'tur' in session and session['tur'] == 'sirket':
        sirket_id = session['kullanici_id']
        db = veritabanina_baglan()
        imlec = db.cursor()
        
        # İlanları ve her ilana gelen BAŞVURU SAYISINI çekiyoruz
        # LEFT JOIN kullandık ki başvurusu olmayan ilanlar da listeden silinmesin.
        sorgu = """
            SELECT i.IlanID, i.Baslik, i.Aciklama, COUNT(b.BasvuruID) as BasvuruSayisi
            FROM Ilanlar i
            LEFT JOIN Basvurular b ON i.IlanID = b.IlanID
            WHERE i.SirketID = ?
            GROUP BY i.IlanID, i.Baslik, i.Aciklama
        """
        imlec.execute(sorgu, (sirket_id,))
        sirketin_ilanlari = imlec.fetchall()
        
        # 2. Toplam İlan Sayısı
        ilan_sayisi = len(sirketin_ilanlari)

        # 3. Şirketin tüm ilanlarına gelen TOPLAM başvuru sayısı (Dashboard için)
        imlec.execute("""
            SELECT COUNT(b.BasvuruID) 
            FROM Basvurular b 
            JOIN Ilanlar i ON b.IlanID = i.IlanID 
            WHERE i.SirketID = ?
        """, (sirket_id,))
        toplam_basvuru = imlec.fetchone()[0] or 0

        # 4. Grafik için durum dağılımı (Kabul, Red, Beklemede vs.)
        imlec.execute("""
            SELECT b.Durum, COUNT(*) 
            FROM Basvurular b
            JOIN Ilanlar i ON b.IlanID = i.IlanID
            WHERE i.SirketID = ?
            GROUP BY b.Durum
        """, (sirket_id,))
        
        durum_sayilari = dict(imlec.fetchall())
        
        grafik_verisi = {
            'bekleyen': durum_sayilari.get('Beklemede', 0),
            'kabul': durum_sayilari.get('Kabul', 0),
            'red': durum_sayilari.get('Red', 0),
            'mulakat': durum_sayilari.get('Mülakat', 0) or durum_sayilari.get('Mulakat', 0)
        }
        
        db.close()

        # Verileri HTML'e gönderiyoruz
        return render_template('sirket_panel.html', 
                               ilanlar=sirketin_ilanlari, 
                               ilan_sayisi=ilan_sayisi, 
                               basvuru_sayisi=toplam_basvuru,
                               grafik=grafik_verisi)
    
    return redirect('/giris')

@app.route('/basvuru-cek/<int:ilan_id>')
def basvuru_cek(ilan_id):
    if 'tur' in session and session['tur'] == 'aday':
        aday_id = session['kullanici_id']
        db = veritabanina_baglan()
        imlec = db.cursor()

        # Güvenlik: Sadece "Beklemede" olan başvuruları geri çekmeye izin veriyoruz
        sorgu = "DELETE FROM Basvurular WHERE IlanID = ? AND AdayID = ? AND Durum = 'Beklemede'"
        imlec.execute(sorgu, (ilan_id, aday_id))
        
        if imlec.rowcount > 0:
            db.commit()
            flash("Başvurunuz başarıyla geri çekildi!", "success")
        else:
            # Eğer durum 'Kabul' veya 'Red' ise silinmez
            flash("Süreci başlamış başvuruları geri çekemezsiniz.", "danger")
            
        db.close()
        return redirect('/aday-panel')
    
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

    imlec.execute("SELECT Baslik, ArananOzellikler, Aciklama FROM Ilanlar WHERE IlanID = ?", (ilan_id,))
    ilan_verisi = imlec.fetchone()
    
    if not ilan_verisi:
        db.close()
        return "İlan bulunamadı!"
        
    ilan_baslik = ilan_verisi[0] 
    ilan_nitelik = ilan_verisi[1]
    ilan_aciklama = ilan_verisi[2]

    imlec.execute("SELECT AdSoyad, Eposta, Telefon, AyiklananYetenekler, CvDosyaYolu FROM Adaylar")
    adaylar = imlec.fetchall()  

    sonuclar = []
    for aday in adaylar:
        final_skor = merkezi_skor_hesapla(ilan_verisi[0], ilan_verisi[1], ilan_verisi[2], aday[3])
        
        if final_skor > 0:
            sonuclar.append({
                'ad': aday[0] or "İsimsiz Aday",
                'eposta': aday[1],
                'telefon': aday[2],
                'yetenekler': aday[3] if aday[3] else "Veri yok",
                'skor': final_skor,
                'cv_dosya': aday[4]
            })

    sonuclar.sort(key=lambda x: x['skor'], reverse=True)
    en_iyi_adaylar = sonuclar[:10]

    db.close()
    return render_template('eslesen_adaylar.html', ilan_baslik=ilan_baslik, eslesmeler=en_iyi_adaylar)

@app.route('/basvuru-yap/<int:ilan_id>', methods=['GET', 'POST'])
def basvuru_yap(ilan_id):
    if 'tur' in session and session['tur'] == 'aday':
        aday_id = session['kullanici_id']
        db = veritabanina_baglan()
        imlec = db.cursor()

        # --- KRİTİK CV KONTROLÜ BAŞLANGIÇ ---
        imlec.execute("SELECT CvDosyaYolu FROM Adaylar WHERE AdayID = ?", (aday_id,))
        aday_verisi = imlec.fetchone()

        # Eğer CV_Yolu NULL ise veya boş string ise
        if not aday_verisi or not aday_verisi[0]:
            db.close()
            flash("Dikkat! Başvuru yapabilmek için önce sistemimize bir CV yüklemelisin.", "warning")
            return redirect('/cv-yukle')

    if 'tur' in session and session['tur'] == 'aday':
        aday_id = session['kullanici_id'] #bu kısımda giris yapan kisinin id sini sessiondan çekiyoruz.
        db = veritabanina_baglan()
        imlec = db.cursor()

        try:
            # 1.kontrol kısmı: Aday bu ilana daha önce başvurmuş mu?
            imlec.execute("SELECT * FROM Basvurular WHERE IlanID = ? AND AdayID = ?", (ilan_id, aday_id))
            if imlec.fetchone(): #eğer bu ikili veritabanında bulunuyorsa bunu engelliyoruz:
                return "Bu ilana zaten başvurunuz bulunmaktadır!"

            # 2.kısım: İlan verisini çekiyoruz (Başlık ve Özellikleri birleştirip ağırlık veriyoruz)
            imlec.execute("SELECT Baslik, ArananOzellikler, Aciklama FROM Ilanlar WHERE IlanID = ?", (ilan_id,))
            ilan_sonuc = imlec.fetchone()
            
            if ilan_sonuc:
                # ÖNEMLİ: Başlığı ve Aranan Özellikleri 3'er kez tekrar ederek ağırlığını arttırıyoruz!
                ilan_baslik = (ilan_sonuc[0] + " ") * 3
                ilan_ozellik = (ilan_sonuc[1] + " ") * 3
                ilan_aciklama = ilan_sonuc[2]
                
                ilan_metni = ilan_baslik + ilan_ozellik + ilan_aciklama
            else:
                return "Hata: İlan bulunamadı!"

            # 3. Adayın yeteneklerini çekiyoruz bu kısımda ise:
            imlec.execute("SELECT AyiklananYetenekler FROM Adaylar WHERE AdayID = ?", (aday_id,))
            aday_sonuc = imlec.fetchone()
            if aday_sonuc:
                aday_metni = aday_sonuc[0] if aday_sonuc[0] else ""
            else:
            # Bir id hatası olursa kullanıcıyı uyarıyoruz bu kısımda:
                flash("Profil bilgileriniz eksik veya aday bulunamadı!", "danger")
                return redirect('/aday-panel')
            # 4. AI Hesaplaması
            uyum_skoru = merkezi_skor_hesapla(ilan_sonuc[0], ilan_sonuc[1], ilan_sonuc[2], aday_metni)


            # 5. VERİTABANINA KAYIT ETME KISMI: Başvuruyu skorla beraber kaydediyoruz basvurular tablomuza veritabanındaki:
            sql_komutu = """
                INSERT INTO Basvurular (IlanID, AdayID, UyumSkoru, Durum, BasvuruTarihi) 
                VALUES (?, ?, ?, 'Beklemede', GETDATE())
            """
            imlec.execute(sql_komutu, (ilan_id, aday_id, uyum_skoru))
            db.commit()
            # Bildirim kısmı:
            flash(f"Başvurunuz başarıyla alındı! Yapay zeka skorunuz: %{uyum_skoru}", "success")
                        
            # Başarılıysa adayı tekrar panele gönder
            return redirect('/aday-panel')
        
        except Exception as hata:
            return "Başvuru işlemi sırasında bir hata oluştu: " + str(hata)
        finally:
            db.close()
            
            
    return redirect('/giris')

@app.route('/ilan-basvurulari/<int:ilan_id>')
def ilan_basvurulari(ilan_id):
    if 'tur' in session and session['tur'] == 'sirket':
        db = veritabanina_baglan()
        imlec = db.cursor()

        # KRİTİK DEĞİŞİKLİK: Tüm adayları çekiyoruz, en yüksek skorlu ve en yeni kararlar üstte görünsün
        sorgu = """
            SELECT a.AdSoyad, a.Eposta, b.UyumSkoru, b.Durum, b.BasvuruID, a.Telefon
            FROM Basvurular b
            JOIN Adaylar a ON b.AdayID = a.AdayID
            WHERE b.IlanID = ?
            ORDER BY 
                CASE WHEN b.Durum = 'Beklemede' THEN 0 ELSE 1 END, -- Önce bekleyenleri göster
                b.UyumSkoru DESC -- Sonra skora göre sırala
        """
        imlec.execute(sorgu, (ilan_id,))
        basvurular = imlec.fetchall()
        
        imlec.execute("SELECT Baslik FROM Ilanlar WHERE IlanID = ?", (ilan_id,))
        sonuc = imlec.fetchone()
        ilan_basligi = sonuc[0] if sonuc else "İlan"

        db.close()
        return render_template('ilan_basvurulari.html', basvurular=basvurular, ilan_basligi=ilan_basligi)
    
    return redirect('/giris')

@app.route('/basvuru-durum-guncelle/<int:basvuru_id>/<string:yeni_durum>')
def basvuru_durum_guncelle(basvuru_id, yeni_durum):
    if 'tur' in session and session['tur'] == 'sirket':
        db = veritabanina_baglan()
        imlec = db.cursor()

        imlec.execute("SELECT Durum FROM Basvurular WHERE BasvuruID = ?", (basvuru_id,))
        mevcut_kayit = imlec.fetchone()
        
        if mevcut_kayit and mevcut_kayit[0] == yeni_durum:
            # Eğer adayın durumu zaten 'Kabul', 'Red' veya 'Mülakat' ise ve aynı butona basıldıysa
            # Hiçbir şey yapma, veritabanını yorma, direkt geri dön.
            db.close()
            return redirect(request.referrer)

        # 1. Başvuru durumunu veritabanında güncelle
        imlec.execute("UPDATE Basvurular SET Durum = ? WHERE BasvuruID = ?", (yeni_durum, basvuru_id))
        
        # 2. Aday, İlan ve ŞİRKET bilgilerini çekiyoruz
        sorgu = """
            SELECT b.AdayID, i.Baslik, a.Eposta, a.AdSoyad, s.SirketAdi, s.Eposta
            FROM Basvurular b 
            JOIN Ilanlar i ON b.IlanID = i.IlanID 
            JOIN Adaylar a ON b.AdayID = a.AdayID
            JOIN Sirketler s ON i.SirketID = s.SirketID
            WHERE b.BasvuruID = ?
        """
        imlec.execute(sorgu, (basvuru_id,))
        bilgi = imlec.fetchone()
        
        if bilgi:
            aday_id, ilan_baslik, aday_mail, aday_ad, sirket_adi, sirket_mail = bilgi
            
            # Mesaj Taslakları
            if yeni_durum == 'Kabul':
                mesaj = (f"Tebrikler {aday_ad}! {sirket_adi} firması, '{ilan_baslik}' ilanı için başvurunuzu KABUL etti. "
                         f"Detaylı bilgi ve süreç için {sirket_mail} adresinden bizimle iletişime geçebilirsiniz.")
            elif yeni_durum == 'Red':
                mesaj = (f"Sayın {aday_ad}, {sirket_adi} firması, '{ilan_baslik}' ilanı için başvurunuzu inceledi. "
                         f"Şu aşamada olumlu ilerleyemediğimizi bildirmek isteriz. İlginiz için teşekkürler.")
            elif yeni_durum == 'Mülakat':
                mesaj = (f"Merhaba {aday_ad}! {sirket_adi} firması, '{ilan_baslik}' ilanı için sizi mülakata davet ediyor! "
                         f"Randevu planlamak için lütfen en kısa sürede {sirket_mail} adresine yazınız.")
            else:
                mesaj = f"{sirket_adi} firması, '{ilan_baslik}' ilanı için durumunuzu güncelledi: {yeni_durum}"

            # 3. Bildirimler Tablosuna Yaz
            imlec.execute("INSERT INTO Bildirimler (AdayID, Mesaj) VALUES (?, ?)", (aday_id, mesaj))
            
            print("\n" + "="*50)
            print(f" OTOMATİK SİSTEM BİLGİSİ: MAİL GÖNDERİLDİ")
            print(f" GÖNDEREN: {sirket_adi} ({sirket_mail})")
            print(f" ALICI: {aday_mail}")
            print(f" MESAJ: {mesaj}")
            print("="*52 + "\n")

        db.commit()
        db.close()
        flash(f"İşlem başarılı. Aday durumu '{yeni_durum}' yapıldı.", "success")
        return redirect(request.referrer) 
    
    return redirect('/giris')

@app.route('/bana-uygun-ilanlar')
def bana_uygun_ilanlar():
    if 'tur' in session and session['tur'] == 'aday':
        aday_id = session['kullanici_id']
        db = veritabanina_baglan()
        imlec = db.cursor()

        # 1. Adayın yeteneklerini çekiyoruz
        imlec.execute("SELECT AyiklananYetenekler FROM Adaylar WHERE AdayID = ?", (aday_id,))
        aday_verisi = imlec.fetchone()
        
        if not aday_verisi or not aday_verisi[0]:
            flash("Sana uygun ilanları bulabilmemiz için önce bir CV yüklemelisin!", "warning")
            return redirect('/cv-yukle')
            
        aday_metni = aday_verisi[0]

        # 2. Tüm ilanları ve ilanı veren şirket isimlerini çekiyoruz
        imlec.execute("""
            SELECT i.IlanID, i.Baslik, i.ArananOzellikler, i.Aciklama, s.SirketAdi 
            FROM Ilanlar i
            JOIN Sirketler s ON i.SirketID = s.SirketID
        """)
        tum_ilanlar = imlec.fetchall()

        sonuclar = []
        for ilan in tum_ilanlar:
            skor = merkezi_skor_hesapla(ilan[1], ilan[2], ilan[3], aday_metni)
            
            # Sadece %15'in üzerinde uyumu olanları listeye al
            if skor > 15.0: 
                sonuclar.append({
                    'ilan_id': ilan[0],
                    'baslik': ilan[1],
                    'sirket': ilan[4],
                    'aciklama': ilan[3],
                    'skor': skor
                })

        # 3. Skorları yüksekten düşüğe doğru sırala ve ilk 10'u al
        sonuclar.sort(key=lambda x: x['skor'], reverse=True)
        en_iyi_ilanlar = sonuclar[:10]

        db.close()
        return render_template('bana_uygun_ilanlar.html', ilanlar=en_iyi_ilanlar)
        
    return redirect('/giris')

@app.route('/ilan-duzenle/<int:ilan_id>', methods=['GET', 'POST'])
def ilan_duzenle(ilan_id):
    if 'tur' not in session or session['tur'] != 'sirket':
        return redirect('/giris')

    db = veritabanina_baglan()
    imlec = db.cursor()

    if request.method == 'POST':
        yeni_baslik = request.form['baslik']
        yeni_nitelikler = request.form['nitelikler']
        yeni_aciklama = request.form['aciklama']

        # İlanı Güncelle
        sorgu = "UPDATE Ilanlar SET Baslik = ?, ArananOzellikler = ?, Aciklama = ? WHERE IlanID = ? AND SirketID = ?"
        imlec.execute(sorgu, (yeni_baslik, yeni_nitelikler, yeni_aciklama, ilan_id, session['kullanici_id']))
        
        imlec.execute("""
            SELECT b.AdayID, a.AyiklananYetenekler 
            FROM Basvurular b 
            JOIN Adaylar a ON b.AdayID = a.AdayID 
            WHERE b.IlanID = ?
        """, (ilan_id,))
        basvurular = imlec.fetchall()

        for aday_id, yetenekler in basvurular:
            guncel_skor = merkezi_skor_hesapla(yeni_baslik, yeni_nitelikler, yeni_aciklama, yetenekler)
            imlec.execute("UPDATE Basvurular SET UyumSkoru = ? WHERE IlanID = ? AND AdayID = ?", 
                          (guncel_skor, ilan_id, aday_id))

        db.commit()
        db.close()
        flash("İlan ve tüm skorlar başarıyla güncellendi!", "success")
        return redirect('/sirket-panel')

    # GET isteği: Mevcut ilan bilgilerini forma doldurmak için çekiyoruz
    imlec.execute("SELECT Baslik, ArananOzellikler, Aciklama FROM Ilanlar WHERE IlanID = ? AND SirketID = ?", 
                  (ilan_id, session['kullanici_id']))
    ilan = imlec.fetchone()
    db.close()

    # 2. GÜVENLİK: İlan veritabanında yoksa veya bu şirkete ait değilse geri gönder
    if ilan:
        return render_template('ilan_duzenle.html', ilan=ilan, ilan_id=ilan_id)
    else:
        flash("Hata: İlan bulunamadı veya düzenleme yetkiniz yok!", "danger")
        return redirect('/sirket-panel')

if __name__ == '__main__':
    print("----------------------------------------")
    print("Gerçek NLP Yapay Zeka Destekli Sistem Baslatiliyor...")
    print("----------------------------------------")
    app.run(debug=True)

    
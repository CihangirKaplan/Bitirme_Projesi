import pyodbc
import requests
import re

def veritabanina_baglan():
    baglanti_cumlesi = (
        "Driver={ODBC Driver 17 for SQL Server};"
        "Server=localhost;"
        "Database=KariyerPlatformuDB;"
        "Trusted_Connection=yes;"
    )
    return pyodbc.connect(baglanti_cumlesi)

# --- HTML TEMİZLEYİCİ ---
def html_temizle(metin):
    if not metin:
        return ""
    temiz_metin = re.sub(r'<[^>]+>', ' ', metin) # Regex ile metindeki tüm HTML etiketlerini temizler.
    return " ".join(temiz_metin.split())        # Gereksiz boşlukları ve satır başlarını silerek metni düzeltir.

print(" CANLI API BAĞLANTISI KURULUYOR...")
print("Finans, İK, Tasarım, Satış ve Teknoloji ilanları çekiliyor...\n")

api_url = "https://remotive.com/api/remote-jobs?limit=60"

try:
    cevap = requests.get(api_url)  # Belirlenen API adresine HTTP GET isteği göndererek verileri çeker.
    veri = cevap.json()         # API'den gelen ham metni, Python'ın anlayacağı JSON (sözlük) yapısına dönüştürür.
    ilanlar_listesi = veri.get("jobs", [])[:60] # En güncel 60 karışık ilanı alıyorum
    
    if not ilanlar_listesi:
        print("API'den veri alınamadı! İnternet bağlantını kontrol et.")
        exit()
        
    print(f"API'den {len(ilanlar_listesi)} adet KARIŞIK SEKTÖR iş ilanı indirildi!\n")

    db = veritabanina_baglan()
    imlec = db.cursor()
    
    basarili_ilan = 0
    eklenen_sirketler = {} 

    for ilan in ilanlar_listesi:
        sirket_adi = ilan.get("company_name", "Global Company")
        baslik = ilan.get("title", "Professional")
        kategori = ilan.get("category", "General")
        
        ham_aciklama = ilan.get("description", "")  # İlanın ham HTML metni çekilir.
        temiz_aciklama = html_temizle(ham_aciklama)[:3500]  # HTML temizlenir ve veri bütünlüğü için 3500 karaktere limitlenir.
        
        if sirket_adi not in eklenen_sirketler:
            eposta = f"hr@{sirket_adi.lower().replace(' ', '')[:15]}.com"  # Şirket isminden otomatik ve benzersiz bir kurumsal e-posta üretilir.
            sifre = "Api123!"    # API üzerinden gelen şirketler için standart bir başlangıç şifresi atanır.
            
            try:
                imlec.execute("INSERT INTO Sirketler (SirketAdi, Eposta, Sifre, Sektor) VALUES (?, ?, ?, ?)", 
                              (sirket_adi, eposta, sifre, kategori))
                db.commit()
                
                imlec.execute("SELECT SirketID FROM Sirketler WHERE SirketAdi = ?", (sirket_adi,))
                sirket_id = imlec.fetchone()[0]
                eklenen_sirketler[sirket_adi] = sirket_id   # Şirket, sözlüğe eklenerek tekrar kaydedilmesi önlenir.
            except Exception as e:
                continue
        
        if sirket_adi in eklenen_sirketler:
            sirket_id = eklenen_sirketler[sirket_adi]
            
            try:
                # API'deki etiketler birleştirilerek 'Aranan Özellikler' sütununa dönüştürülür.
                etiketler = ", ".join(ilan.get("tags", []))
                aranan_ozellikler = etiketler if etiketler else kategori
                
                imlec.execute("INSERT INTO Ilanlar (SirketID, Baslik, Aciklama, ArananOzellikler) VALUES (?, ?, ?, ?)",
                              (sirket_id, baslik, temiz_aciklama, aranan_ozellikler))
                basarili_ilan += 1
                print(f" [+] Eklendi: {sirket_adi} ({kategori}) - {baslik}")
            except Exception as e:
                pass

    db.commit()
    db.close()
    
    print("\n" + "="*60)
    print(f"İŞLEM TAMAM! {len(eklenen_sirketler)} Gerçek Şirket ve {basarili_ilan} Karışık İlan aktarıldı.")
    print("="*60)

except Exception as e:
    print(f"Kritik Hata: {e}")
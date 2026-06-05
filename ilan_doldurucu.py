import pyodbc
import requests # API'den veri çekmek için gerekli kütüphane
import re     #regex ile metin temizleme (HTML silme gibi)

APP_ID = "adde8352"
APP_KEY = "0649b6925bba6cb11e85432f902db6a3"

def veritabanina_baglan():
    return pyodbc.connect(
        "Driver={ODBC Driver 17 for SQL Server};"
        "Server=localhost;"
        "Database=KariyerPlatformuDB;"
        "Trusted_Connection=yes;"
    )

#API’den gelen açıklamalarda HTML olabilir onları temizliyoruz.
def html_temizle(metin):
    if not metin: return ""
    temiz = re.sub(r'<[^>]+>', ' ', metin)
    return " ".join(temiz.split())


sektorler = ["CHEF", "TEACHER", "AVIATION", "ACCOUNTANT", "ENGINEERING", "HEALTHCARE", "AGRICULTURE", "SALES", "HR"]

print("AKILLI İLAN DOLDURMA MOTORU BAŞLATILDI...")

db = veritabanina_baglan()
imlec = db.cursor()

for sektor in sektorler:
    print(f"\n[*] '{sektor}' kategorisi için ilanlar çekiliyor...")
    

    api_url = f"https://api.adzuna.com/v1/api/jobs/gb/search/1?app_id={APP_ID}&app_key={APP_KEY}&results_per_page=10&what={sektor}"
    
    try:
        cevap = requests.get(api_url)
        if cevap.status_code == 200: # Başarılı istek
            ilanlar = cevap.json().get('results', []) #Gelen JSON içinden results listesi alınıyor
            for ilan in ilanlar:
                sirket_adi = ilan.get('company', {}).get('display_name', 'Global Corp')
                baslik = ilan.get('title', 'Professional Role')
                aciklama = html_temizle(ilan.get('description', ''))[:3500]
                
                # 1. Şirketi ekleme eğer yoksa:
                try:
                    eposta = f"hr@{sirket_adi.lower().replace(' ', '')[:10]}.com"
                    imlec.execute("INSERT INTO Sirketler (SirketAdi, Eposta, Sifre, Sektor) VALUES (?, ?, 'Api123!', ?)", 
                                  (sirket_adi, eposta, sektor)) 
                    db.commit()
                except Exception as e:
                    print("Hata:", e)

                # 2. Şirket ID al ve İlanı ekleme:
                imlec.execute("SELECT SirketID FROM Sirketler WHERE SirketAdi = ?", (sirket_adi,))
                res = imlec.fetchone()
                if res:
                    try:
                        imlec.execute("INSERT INTO Ilanlar (SirketID, Baslik, Aciklama, ArananOzellikler) VALUES (?, ?, ?, ?)",
                                      (res[0], baslik, aciklama, sektor))
                        print(f"  [+] Eklendi: {baslik}")
                    except Exception as e:
                        print("Hata:", e)
            db.commit()
    except Exception as e:
        print(f"  [!] Hata: {e}")

db.close()
print("\n[!] İşlem tamamlandı.İlanlar veritabanına kaydedildi.")
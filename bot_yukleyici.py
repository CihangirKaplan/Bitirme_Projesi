import os
import pyodbc
import pdfplumber
import re
import random

def veritabanina_baglan():
    baglanti_cumlesi = (
        "Driver={ODBC Driver 17 for SQL Server};"
        "Server=localhost;"
        "Database=KariyerPlatformuDB;"
        "Trusted_Connection=yes;"
    )
    return pyodbc.connect(baglanti_cumlesi)

ilk_isimler = [
    "James", "Mary", "John", "Patricia", "Robert", "Jennifer", "Michael", "Linda", "William", "Elizabeth", 
    "David", "Barbara", "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah", "Charles", "Karen", 
    "Christopher", "Nancy", "Daniel", "Lisa", "Matthew", "Betty", "Anthony", "Margaret", "Mark", "Sandra", 
    "Donald", "Ashley", "Steven", "Kimberly", "Paul", "Emily", "Andrew", "Donna", "Joshua", "Michelle", 
    "Kenneth", "Carol", "Kevin", "Amanda", "Brian", "Melissa", "George", "Deborah", "Edward", "Stephanie", 
    "Ronald", "Rebecca", "Timothy", "Sharon", "Jason", "Laura", "Jeffrey", "Cynthia", "Ryan", "Kathleen", 
    "Jacob", "Amy", "Gary", "Shirley", "Nicholas", "Angela", "Eric", "Helen", "Jonathan", "Anna", 
    "Stephen", "Brenda", "Larry", "Pamela", "Justin", "Nicole", "Scott", "Emma", "Brandon", "Samantha", 
    "Benjamin", "Katherine", "Samuel", "Christine", "Gregory", "Debra", "Frank", "Rachel", "Alexander", "Catherine", 
    "Patrick", "Carolyn", "Raymond", "Janet", "Jack", "Ruth", "Dennis", "Maria", "Jerry", "Heather"
]

soyisimler = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez", 
    "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin", 
    "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", 
    "Walker", "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores", 
    "Green", "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell", "Carter", "Roberts", 
    "Gomez", "Phillips", "Evans", "Turner", "Diaz", "Parker", "Cruz", "Edwards", "Collins", "Reyes", 
    "Stewart", "Morris", "Morales", "Murphy", "Cook", "Rogers", "Gutierrez", "Ortiz", "Morgan", "Cooper", 
    "Peterson", "Bailey", "Reed", "Kelly", "Howard", "Ramos", "Kim", "Cox", "Ward", "Richardson", 
    "Watson", "Brooks", "Chavez", "Wood", "James", "Bennett", "Gray", "Mendoza", "Ruiz", "Hughes", 
    "Price", "Alvarez", "Castillo", "Sanders", "Patel", "Myers", "Long", "Ross", "Foster", "Powell"
]

def cv_den_bilgi_cikar(pdf_yolu):
    tum_metin = ""
    try:
        # pdfplumber kullanarak PDF'deki her sayfayı metne dönüştürür.
        with pdfplumber.open(pdf_yolu) as pdf:
            for sayfa in pdf.pages:
                yazi = sayfa.extract_text()
                if yazi:
                    tum_metin += yazi + "\n"
        
        if not tum_metin:
            return None
        # Regex (Düzenli İfadeler) ile metin içinden e-posta adresini ayıklar.
        email_match = re.search(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', tum_metin)
        eposta = email_match.group(0) if email_match else None

        # Regex ile farklı formatlardaki telefon numaralarını (xxx-xxx-xxxx) tespit eder.
        tel_match = re.search(r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', tum_metin)
        telefon = tel_match.group(0) if tel_match else None
        # Metni temizleyerek (alt satırları ve boşlukları silerek) ilk 3500 karakteri alır.
        sql_metin = " ".join(tum_metin.lower().split())[:3500]

        return {
            "eposta": eposta,
            "telefon": telefon,
            "metin": sql_metin
        }
    except:
        return None

klasor_yolu = 'cv_deposu'
# Klasördeki sadece yeni ve uygun formatlı PDF dosyalarını listeler.
dosyalar = [d for d in os.listdir(klasor_yolu) if d.endswith('.pdf') and not d.startswith('aday_') and d != 'test_cv.pdf']
toplam_dosya = len(dosyalar)

if toplam_dosya == 0:
    print("Klasörde hiç PDF bulunamadı!")
    exit()

print(f" BIG DATA MOTORU ÇALIŞIYOR...")
print(f"Klasörde {toplam_dosya} adet CV var. Sadece YENİ olanlar veritabanına eklenecek...\n")

db = veritabanina_baglan()
imlec = db.cursor()
# Tekrarlanan kaydı önlemek için veritabanında zaten kayıtlı olan CV yollarını bir sete (küme) çeker.
imlec.execute("SELECT CVDosyaYolu FROM Adaylar")
mevcut_cvler = set(row[0] for row in imlec.fetchall())

basarili = 0
atlanan = 0

for i, dosya in enumerate(dosyalar, 1):
    # Eğer dosya zaten veritabanında varsa işlem yapmadan atlar.
    if dosya in mevcut_cvler:
        atlanan += 1
        if atlanan % 100 == 0:
            print(f" {atlanan} adet eski CV atlandı...")
        continue

    dosya_yolu = os.path.join(klasor_yolu, dosya)
    bilgiler = cv_den_bilgi_cikar(dosya_yolu) # PDF'den bilgileri ayıklar.
    
    if not bilgiler:
        continue
    # PDF'de isim yoksa anonimlik için havuzdan rastgele isim/soyisim üretir.
    rastgele_isim = f"{random.choice(ilk_isimler)} {random.choice(soyisimler)}"
    eposta = bilgiler["eposta"] if bilgiler["eposta"] else f"{rastgele_isim.lower().replace(' ', '.')}{i}@mail.com"
    telefon = bilgiler["telefon"] if bilgiler["telefon"] else f"555-{random.randint(100,999)}-{random.randint(1000,9999)}"
    rastgele_sifre = f"Pw{random.randint(1000, 9999)}!"
    
    try:
        # Ayıklanan ve üretilen tüm verileri 'Adaylar' tablosuna kaydeder.
        sql_komutu = "INSERT INTO Adaylar (AdSoyad, Eposta, Sifre, Telefon, CVDosyaYolu, AyiklananYetenekler) VALUES (?, ?, ?, ?, ?, ?)"
        imlec.execute(sql_komutu, (rastgele_isim, eposta, rastgele_sifre, telefon, dosya, bilgiler["metin"]))
        basarili += 1
        print(f"[{i}/{toplam_dosya}] YENİ EKLENDİ: {rastgele_isim} ({dosya})")
        # Her 20 kayıtta bir veritabanını güncelleyerek performansı optimize eder.
        if basarili % 20 == 0:
            db.commit()
            
    except Exception as e:
        print(f"[{i}/{toplam_dosya}]  Hata: {e}")

db.commit()
db.close()
print("\n" + "="*50)
print(f"İŞLEM TAMAM! {atlanan} eski CV atlandı, {basarili} YENİ CV veritabanına eklendi.")
print("="*50)
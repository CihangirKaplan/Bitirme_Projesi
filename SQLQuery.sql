CREATE DATABASE KariyerPlatformuDB;
GO
USE KariyerPlatformuDB;
GO

-- 1. Þirketler (Baðýmsýz tablo)
CREATE TABLE Sirketler (
    SirketID INT PRIMARY KEY IDENTITY(1,1),  
    SirketAdi NVARCHAR(100) NOT NULL,      
    Eposta NVARCHAR(100) UNIQUE NOT NULL,    
    Sifre NVARCHAR(255) NOT NULL,            
    Sektor NVARCHAR(50),                    
    Aciklama NVARCHAR(MAX),                 
    KayitTarihi DATETIME DEFAULT GETDATE()   
);

-- 2. Adaylar (Baðýmsýz tablo)
CREATE TABLE Adaylar (
    AdayID INT PRIMARY KEY IDENTITY(1,1),
    AdSoyad NVARCHAR(100) NOT NULL,
    Eposta NVARCHAR(100) UNIQUE NOT NULL,
    Sifre NVARCHAR(255) NOT NULL,
    Telefon NVARCHAR(20),
    CvDosyaYolu NVARCHAR(500),                
    AyiklananYetenekler NVARCHAR(MAX),        
    KayitTarihi DATETIME DEFAULT GETDATE()
);

-- 3. Ilanlar (Sirketler'e baðlý)
CREATE TABLE Ilanlar (
    IlanID INT IDENTITY(1,1) PRIMARY KEY,
    SirketID INT NOT NULL, 
    Baslik NVARCHAR(100) NOT NULL,
    Aciklama NVARCHAR(MAX),
    ArananOzellikler NVARCHAR(MAX),
    Tarih DATETIME DEFAULT GETDATE(),
    CONSTRAINT FK_Ilanlar_Sirketler FOREIGN KEY (SirketID) REFERENCES Sirketler(SirketID)
);

-- 4. Basvurular (Ilanlar ve Adaylar'a baðlý tablo)
CREATE TABLE Basvurular (
    BasvuruID INT PRIMARY KEY IDENTITY(1,1),
    IlanID INT NOT NULL,
    AdayID INT NOT NULL,
    UyumSkoru FLOAT,                                         
    Durum NVARCHAR(50) DEFAULT 'Beklemede', 
    BasvuruTarihi DATETIME DEFAULT GETDATE(),
    CONSTRAINT FK_Basvuru_Ilan FOREIGN KEY (IlanID) REFERENCES Ilanlar(IlanID),
    CONSTRAINT FK_Basvuru_Aday FOREIGN KEY (AdayID) REFERENCES Adaylar(AdayID)
);

select * from Ilanlar
INSERT INTO Sirketler (SirketAdi, Eposta, Sifre, Sektor, Aciklama)
VALUES 
('Aselsan', 'ik@aselsan.com.tr', '1234', 'Savunma Sanayi', 'Türkiye''nin teknoloji üssü.'),
('Getir', 'kariyer@getir.com', '1234', 'Yazýlým', 'Dakikalar içinde kapýnda.'),
('Baykar', 'ik@baykar.com', '1234', 'Havacýlýk', 'Milli Teknoloji Hamlesi.');
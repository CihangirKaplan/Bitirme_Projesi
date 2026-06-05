
CREATE DATABASE KariyerPlatformuDB;
GO
USE KariyerPlatformuDB;
GO

CREATE TABLE Sirketler (
    SirketID INT PRIMARY KEY IDENTITY(1,1),  
    SirketAdi NVARCHAR(100) NOT NULL,      
    Eposta NVARCHAR(100) UNIQUE NOT NULL,    
    Sifre NVARCHAR(255) NOT NULL,            
    Sektor NVARCHAR(50),                    
    Aciklama NVARCHAR(MAX),                 
    KayitTarihi DATETIME DEFAULT GETDATE()   
);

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

CREATE TABLE Ilanlar (
    IlanID INT IDENTITY(1,1) PRIMARY KEY,
    SirketID INT NOT NULL, 
    Baslik NVARCHAR(100) NOT NULL,
    Aciklama NVARCHAR(MAX),
    ArananOzellikler NVARCHAR(MAX),
    Tarih DATETIME DEFAULT GETDATE(),
    CONSTRAINT FK_Ilanlar_Sirketler FOREIGN KEY (SirketID) REFERENCES Sirketler(SirketID)
);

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

select * from Basvurular

select * from Ilanlar
INSERT INTO Sirketler (SirketAdi, Eposta, Sifre, Sektor, Aciklama)
VALUES 
('Aselsan', 'ik@aselsan.com.tr', '1234', 'Savunma Sanayi', 'T�rkiye''nin teknoloji �ss�.'),
('Getir', 'kariyer@getir.com', '1234', 'Yaz�l�m', 'Dakikalar i�inde kap�nda.'),
('Baykar', 'ik@baykar.com', '1234', 'Havac�l�k', 'Milli Teknoloji Hamlesi.');

SELECT IlanID, Baslik FROM Ilanlar; 

ALTER TABLE Basvurular DROP CONSTRAINT FK_Basvuru_Ilan;

ALTER TABLE Basvurular 
ADD CONSTRAINT FK_Basvuru_Ilan 
FOREIGN KEY (IlanID) REFERENCES Ilanlar(IlanID);

select * from Adaylar 

select * from Basvurular

DELETE FROM Basvurular WHERE UyumSkoru = 0;

select * from Sirketler

select * from Ilanlar

ALTER TABLE Sirketler
ADD CONSTRAINT UQ_SirketAdi UNIQUE (SirketAdi);

CREATE TABLE Bildirimler (
    BildirimID INT PRIMARY KEY IDENTITY(1,1),
    AdayID INT,
    Mesaj TEXT,
    Okundu BIT DEFAULT 0, 
    Tarih DATETIME DEFAULT GETDATE(),
    FOREIGN KEY (AdayID) REFERENCES Adaylar(AdayID)
);

select * from Adaylar where Eposta= 'jessica.gonzalez62@mail.com';
select * from Adaylar
select * from Ilanlar where Baslik='head teacher'
select * from Sirketler

select * from Basvurular
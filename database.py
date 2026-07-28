"""
===================================================================
  DEPO SQLITE VERİTABANI YÖNETİCİSİ (database.py)
===================================================================
Otomatik stok düşme, irsaliye ekleme, stok girişi ve hareket
kayıtlarını yöneten SQLite veritabanı modülü.
===================================================================
"""

import sqlite3
import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "depo.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    # 1. Stoklar Tablosu
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS stoklar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        urun_kodu TEXT UNIQUE NOT NULL,
        urun_adi TEXT NOT NULL,
        miktar REAL NOT NULL,
        birim TEXT NOT NULL DEFAULT 'm²',
        blok TEXT NOT NULL DEFAULT 'A',
        kritik_esik REAL DEFAULT 50,
        guncelleme_tarihi TEXT
    )
    """)

    # 2. İrsaliyeler Tablosu
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS irsaliyeler (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        irsaliye_no TEXT UNIQUE NOT NULL,
        firma_adi TEXT NOT NULL,
        urun_adi TEXT NOT NULL,
        miktar REAL NOT NULL,
        birim TEXT NOT NULL DEFAULT 'adet',
        tarih TEXT NOT NULL,
        durum TEXT DEFAULT 'Tamamlandı'
    )
    """)

    # 3. Stok Hareketleri Tablosu
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS hareketler (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        hareket_tipi TEXT NOT NULL,
        urun_adi TEXT NOT NULL,
        miktar REAL NOT NULL,
        birim TEXT NOT NULL,
        aciklama TEXT,
        tarih TEXT NOT NULL
    )
    """)

    conn.commit()

    # Örnek Başlangıç Verileri (Veritabanı boşsa doldurur)
    cursor.execute("SELECT COUNT(*) FROM stoklar")
    if cursor.fetchone()[0] == 0:
        ornek_stoklar = [
            ('THN-2303', 'Thinsulate TC2303', 450.0, 'm²', 'Blok A', 100),
            ('AKS-1001', 'Akustik Elyaf', 280.0, 'm²', 'Blok B', 50),
            ('PE-5002', 'PE Formülasyon', 120.0, 'm²', 'Blok C', 30),
            ('EPD-8080', 'EPDM Sünger', 310.0, 'm²', 'Blok A', 40),
            ('BNT-0150', 'Akustik Bant A150', 500.0, 'adet', 'Blok D', 100)
        ]
        cursor.executemany("""
        INSERT INTO stoklar (urun_kodu, urun_adi, miktar, birim, blok, kritik_esik, guncelleme_tarihi)
        VALUES (?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
        """, ornek_stoklar)
        conn.commit()

    conn.close()

# -------------------------------------------------------------------
#  VERİTABANI SORGULARI & İŞLEMLERİ
# -------------------------------------------------------------------

def get_all_stocks():
    conn = get_db()
    stocks = conn.execute("SELECT * FROM stoklar ORDER BY miktar DESC").fetchall()
    conn.close()
    return [dict(s) for s in stocks]

def get_all_invoices():
    conn = get_db()
    invoices = conn.execute("SELECT * FROM irsaliyeler ORDER BY id DESC LIMIT 10").fetchall()
    conn.close()
    return [dict(i) for i in invoices]

def get_all_movements():
    conn = get_db()
    movements = conn.execute("SELECT * FROM hareketler ORDER BY id DESC LIMIT 10").fetchall()
    conn.close()
    return [dict(m) for m in movements]

def decrease_stock(urun_query, miktar, birim='m²'):
    """Veritabanından stok düşer (UPDATE + INSERT HAREKET)."""
    conn = get_db()
    cursor = conn.cursor()
    
    # Ürünü bul (LIKE araması)
    row = cursor.execute("SELECT * FROM stoklar WHERE LOWER(urun_adi) LIKE LOWER(?) OR LOWER(urun_kodu) LIKE LOWER(?)", 
                         (f"%{urun_query}%", f"%{urun_query}%")).fetchone()
    
    if not row:
        # Varsayılan ilk üründen düş
        row = cursor.execute("SELECT * FROM stoklar ORDER BY id ASC LIMIT 1").fetchone()
    
    if not row:
        conn.close()
        return False, "Veritabanında ürün bulunamadı.", None

    yeni_miktar = max(0.0, row['miktar'] - miktar)
    cursor.execute("UPDATE stoklar SET miktar = ?, guncelleme_tarihi = datetime('now', 'localtime') WHERE id = ?", (yeni_miktar, row['id']))

    # Hareket kaydı yaz
    tarih = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("INSERT INTO hareketler (hareket_tipi, urun_adi, miktar, birim, aciklama, tarih) VALUES (?, ?, ?, ?, ?, ?)",
                   ('STOK ÇIKIŞI', row['urun_adi'], miktar, birim, 'Sesli Komut İle Otomatik Düşüldü', tarih))

    conn.commit()
    conn.close()
    return True, f"{row['urun_adi']} stoktan {miktar} {birim} otomatik düşüldü. (Kalan: {yeni_miktar} {birim})", row['urun_adi']

def increase_stock(urun_query, miktar, birim='m²', blok='A'):
    """Veritabanına stok ekler veya günceller."""
    conn = get_db()
    cursor = conn.cursor()

    row = cursor.execute("SELECT * FROM stoklar WHERE LOWER(urun_adi) LIKE LOWER(?) OR LOWER(urun_kodu) LIKE LOWER(?)", 
                         (f"%{urun_query}%", f"%{urun_query}%")).fetchone()

    if row:
        yeni_miktar = row['miktar'] + miktar
        cursor.execute("UPDATE stoklar SET miktar = ?, guncelleme_tarihi = datetime('now', 'localtime') WHERE id = ?", (yeni_miktar, row['id']))
        urun_adi = row['urun_adi']
    else:
        urun_adi = urun_query.title()
        kodu = f"STK-{int(datetime.datetime.now().timestamp()) % 10000}"
        cursor.execute("INSERT INTO stoklar (urun_kodu, urun_adi, miktar, birim, blok, guncelleme_tarihi) VALUES (?, ?, ?, ?, ?, datetime('now', 'localtime'))",
                       (kodu, urun_adi, miktar, birim, blok))

    tarih = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("INSERT INTO hareketler (hareket_tipi, urun_adi, miktar, birim, aciklama, tarih) VALUES (?, ?, ?, ?, ?, ?)",
                   ('STOK GİRİŞİ', urun_adi, miktar, birim, 'Sesli Komut İle Otomatik Eklendi', tarih))

    conn.commit()
    conn.close()
    return True, f"{urun_adi} veritabanına +{miktar} {birim} stok girişi yapıldı.", urun_adi

def create_invoice_db(firma_adi, urun_adi, miktar, birim='adet'):
    """Veritabanına irsaliye kaydı ekler."""
    conn = get_db()
    cursor = conn.cursor()

    count = cursor.execute("SELECT COUNT(*) FROM irsaliyeler").fetchone()[0]
    irsaliye_no = f"IR-2026-{(count + 101):04d}"
    tarih = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    cursor.execute("INSERT INTO irsaliyeler (irsaliye_no, firma_adi, urun_adi, miktar, birim, tarih, durum) VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (irsaliye_no, firma_adi, urun_adi, miktar, birim, tarih, 'Tamamlandı'))

    conn.commit()
    conn.close()
    return irsaliye_no

if __name__ == '__main__':
    init_db()
    print("Veritabanı başarıyla başlatıldı ve örneklendi!")

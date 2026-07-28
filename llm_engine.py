"""
===================================================================
     AKILLI LLM ASİSTAN MOTORU VE OTONOM VERİTABANI İŞLEYİCİ
===================================================================
Sesli veya metinsel komutları anlar, gerçek SQLite veritabanında
stok düşme (DELETE/UPDATE), irsaliye oluşturma (INSERT) ve stok
girişi işlemlerini otomatik olarak yapar.
===================================================================
"""

import re
import datetime
import database as db

# SQLite veritabanını ilklendir
db.init_db()

def process_ai_command(command_text: str) -> dict:
    """
    Kullanıcının Türkçe sesli komutunu veya yazısını LLM mantığıyla analiz eder,
    SQLite veritabanı işlemlerini otonom gerçekleştirir ve yanıt döner.
    """
    text = command_text.strip()
    t = text.lower()

    entities = extract_entities(text)
    urun = entities.get('urun', 'Thinsulate TC2303')
    miktar = entities.get('miktar', 100.0)
    birim = entities.get('birim', 'm²')
    firma = entities.get('firma', 'Burbant Akustik A.Ş.')
    blok = entities.get('blok', 'A')

    # 1. STOKTAN DÜŞME / SİLME (DELETE - UPDATE STOKLAR)
    if any(w in t for w in ['stoktan düş', 'stoktan çıkar', 'çıkar', 'düş', 'sil', 'düşülsün', 'stoktan eksilt']):
        success, msg, urun_adi = db.decrease_stock(urun, miktar, birim)
        all_stocks = db.get_all_stocks()
        return {
            "success": success,
            "action": "STOK_DUSME",
            "emoji": "🚚",
            "message": f"✅ {msg}",
            "details": {
                "urun": urun_adi or urun,
                "miktar": f"-{miktar} {birim}",
                "islem": "SQLite Veritabanından Otomatik Düşüldü"
            },
            "stocks": all_stocks,
            "invoices": db.get_all_invoices(),
            "movements": db.get_all_movements()
        }

    # 2. İRSALİYE OLUŞTURMA (INSERT IRSALIYELER)
    if any(w in t for w in ['irsaliye', 'sevk irsaliyesi', 'irsaliye aç', 'irsaliye düzenle']):
        ir_no = db.create_invoice_db(firma, urun, miktar, birim='adet')
        return {
            "success": True,
            "action": "IRSALIYE_OLUSTURMA",
            "emoji": "📄",
            "message": f"📄 İrsaliye {ir_no} başarıyla oluşturuldu ve veritabanına kaydedildi!",
            "details": {
                "irsaliye_no": ir_no,
                "firma": firma,
                "urun": urun,
                "miktar": f"{miktar} {birim}"
            },
            "stocks": db.get_all_stocks(),
            "invoices": db.get_all_invoices(),
            "movements": db.get_all_movements()
        }

    # 3. STOK GİRİŞİ / KABUL (INSERT - UPDATE STOKLAR)
    if any(w in t for w in ['stok gir', 'geldi', 'kabul et', 'teslim alındı', 'ekle', 'giriş yap']):
        success, msg, urun_adi = db.increase_stock(urun, miktar, birim, blok)
        return {
            "success": True,
            "action": "STOK_GIRISI",
            "emoji": "📦",
            "message": f"✅ {msg}",
            "details": {
                "urun": urun_adi,
                "miktar": f"+{miktar} {birim}",
                "blok": f"Blok {blok}"
            },
            "stocks": db.get_all_stocks(),
            "invoices": db.get_all_invoices(),
            "movements": db.get_all_movements()
        }

    # 4. STOK SORGULAMA / YÖNLENDİRME (SELECT)
    if any(w in t for w in ['stok', 'durum', 'kaç', 'mevcut', 'bakiye', 'liste', 'özet', 'neredeyim', 'sayfa']):
        stocks = db.get_all_stocks()
        stok_summary = ", ".join([f"{s['urun_adi']}: {s['miktar']} {s['birim']}" for s in stocks[:3]])
        return {
            "success": True,
            "action": "STOK_SORGULA",
            "emoji": "🔍",
            "message": f"📊 Veritabanındaki Anlık Stok Durumu:\n{stok_summary}...",
            "details": {
                "toplam_urun": len(stocks),
                "durum": "SQLite Veritabanı Canlı Bağlı"
            },
            "stocks": stocks,
            "invoices": db.get_all_invoices(),
            "movements": db.get_all_movements()
        }

    # VARSAYILAN GENEL ASİSTAN YANITI
    return {
        "success": True,
        "action": "GENEL_ASISTAN",
        "emoji": "🤖",
        "message": f"🤖 Sesli komutunuz alındı: '{command_text}'. Veritabanı aktif ve hazır.",
        "details": {
            "komut": command_text
        },
        "stocks": db.get_all_stocks(),
        "invoices": db.get_all_invoices(),
        "movements": db.get_all_movements()
    }


def extract_entities(text: str) -> dict:
    entities = {}

    # Miktar + Birim
    m1 = re.search(r'(\d+(?:[.,]\d+)?)\s*(adet|m²|m2|kg|ton|paket|rulo|palet)?', text, re.I)
    if m1:
        entities['miktar'] = float(m1.group(1).replace(',', '.'))
        if m1.group(2):
            entities['birim'] = m1.group(2).replace('m2', 'm²')

    # Ürün Adı
    urun_patterns = [
        r'thinsulate[\s\-][\w\d]+',
        r'\bTC[\s\-]?\d{4}\b',
        r'akustik[\s\-]\w+\s?\w*',
        r'\bPE[\s\-]\w+\s?\w*',
        r'\bEPDM[\s\-]?\w*',
        r'bant[\s\-]\w+\s?\w*',
    ]
    for p in urun_patterns:
        m2 = re.search(p, text, re.I)
        if m2:
            entities['urun'] = m2.group(0).strip()
            break

    # Firma
    m3 = re.search(r'(?:firma|müşteri|tedarikçi)[:\s]+([A-ZÇŞÖĞÜİa-zçşöğüı\s]{3,30})', text, re.I)
    if m3:
        entities['firma'] = m3.group(1).strip()

    # Blok
    m4 = re.search(r'(?:blok|raf)[:\s]*([A-D]\d?)', text, re.I)
    if m4:
        entities['blok'] = m4.group(1).upper()

    return entities

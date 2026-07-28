"""
=== DEPO AI AJANI - Otonom Mesaj Isleme ===
    Gelen mesaj/e-postayi okur, anlar, isler, rapor eder.

Kullanım:
    python depo_agent.py

Nasıl çalışır:
    1. 'inbox/' klasörünü izler
    2. Yeni .txt dosyası gelince okur
    3. NLU ile ne istediğini anlar
    4. İşlemi yapar (stok girişi, irsaliye, stoktan çıkar vb.)
    5. Terminal'de "✅ Şunu yaptım" der ve log'a yazar

Mesaj göndermek için:
    - inbox/ klasörüne herhangi bir .txt dosyası bırakın
    - İçine iş yazışması veya komut yazın
"""

import os
import sys
import io
import re
import json
import time
import datetime
import shutil
from pathlib import Path

# Windows UTF-8 desteği
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass


# ──────────────────────────────────────────────
#  RENK KODLARI (Terminal çıktısı için)
# ──────────────────────────────────────────────
class C:
    RESET  = '\033[0m'
    BOLD   = '\033[1m'
    DIM    = '\033[2m'
    GREEN  = '\033[92m'
    YELLOW = '\033[93m'
    BLUE   = '\033[94m'
    CYAN   = '\033[96m'
    RED    = '\033[91m'
    WHITE  = '\033[97m'
    MAGENTA= '\033[95m'
    # Windows konsolunda renk etkinleştirme
    @staticmethod
    def enable():
        if sys.platform == 'win32':
            os.system('color')

# ──────────────────────────────────────────────
#  KLASÖR YAPISI
# ──────────────────────────────────────────────
BASE_DIR    = Path(__file__).parent
INBOX_DIR   = BASE_DIR / "inbox"
DONE_DIR    = BASE_DIR / "inbox" / "islendi"
LOG_FILE    = BASE_DIR / "agent_log.jsonl"
REPORT_FILE = BASE_DIR / "agent_rapor.txt"

# ──────────────────────────────────────────────
#  NLU ENGİNE — Türkçe Doğal Dil Anlama
# ──────────────────────────────────────────────

INTENT_PATTERNS = {
    'irsaliye_olustur': [
        r'irsaliye\s*(oluştur|yap|düzenle|aç|kes|istiyor|lazım)',
        r'sevk\s*irsaliyesi',
        r'waybill',
    ],
    'stogu_gir': [
        r'(teslim\s*edildi|kabul\s*edildi|geldi|giriş\s*yap|stoka\s*(ekle|al)|received|arrived)',
        r'\d+\s*(adet|m²|m2|kg|ton|paket|rulo|palet).{0,50}(geldi|teslim|kabul|giriş)',
        r'(geldi|teslim|kabul|giriş).{0,50}\d+\s*(adet|m²|m2|kg|ton|paket|rulo|palet)',
    ],
    'stoktan_cikar': [
        r'stoktan?\s*(çıkar|çıkış|al|düş|gönder)',
        r'(sevk\s*et|çıkarılacak|gönderilecek|sevkiyat\s*yap)',
    ],
    'stok_sorgu': [
        r'stok\s*(durumu|bakiye|miktarı|bilgisi)',
        r'kaç\s*adet\s*(var|kaldı|mevcut)',
        r'(mevcut|ne\s*kadar)\s*(stok|ürün)',
        r'envanter\s*(sorgula|listesi|bilgisi)',
    ],
    'siparis_kapat': [
        r'sipariş.{0,30}(kapat|tamamlandı|bitir|güncelle)',
        r'(tamamlandı|bitti)\s*olarak\s*(kapat|işaretle)',
        r'close\s*order',
    ],
    'siparis_olustur': [
        r'(yeni\s*sipariş|sipariş\s*(oluştur|aç|gir|ekle))',
        r'new\s*order',
    ],
}


def detect_intent(text: str) -> str:
    """Metnin ne istediğini tespit eder."""
    t = text.lower()
    for intent, patterns in INTENT_PATTERNS.items():
        for p in patterns:
            if re.search(p, t):
                return intent
    return 'genel_bilgi'


def extract_entities(text: str) -> dict:
    """Metinden ürün, miktar, sipariş no vb. çıkarır."""
    entities = {}

    # Miktar + birim
    m = re.search(r'(\d+(?:[.,]\d+)?)\s*(adet|m²|m2|kg|ton|paket|rulo|palet)', text, re.I)
    if m:
        entities['miktar'] = float(m.group(1).replace(',', '.'))
        entities['birim']  = m.group(2).replace('m2', 'm²')

    # Ürün adı (spesifik kalıplar önce)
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

    # Sipariş / irsaliye no
    m3 = re.search(r'#?((?:SIP|IE|AR|IR|ORD|INV)[\s\-]?\d{4}[\s\-]?\d{2,4})', text, re.I)
    if m3:
        entities['siparis_no'] = m3.group(0).upper().replace(' ', '-')

    # Firma adı
    m4 = re.search(
        r'(?:firma|müşteri|tedarikçi|supplier|from)[:\s]+([A-ZÇŞÖĞÜİa-zçşöğüı\s]{3,35}?)(?:\n|,|\.|;)',
        text, re.I
    )
    if m4:
        entities['firma'] = m4.group(1).strip()

    # Blok / Raf
    m5 = re.search(r'(?:blok|raf|alan|bölge|block)\s*[:\s]*([A-D]\d?)', text, re.I)
    if m5:
        entities['blok'] = m5.group(1).upper()

    return entities


# ──────────────────────────────────────────────
#  İRSALİYE / NUMARA ÜRETİCİ
# ──────────────────────────────────────────────

_counter = {'ir': 0, 'hrk': 0, 'sip': 0}

def gen_no(prefix: str) -> str:
    _counter[prefix.lower()] += 1
    now = datetime.datetime.now()
    return f"{prefix}-{now.year}-{now.strftime('%m')}{now.strftime('%d')}-{_counter[prefix.lower()]:04d}"


# ──────────────────────────────────────────────
#  İŞLEM YÜRÜTÜCÜSÜ
# ──────────────────────────────────────────────

# Simüle stok (gerçek sistemde DB'ye bağlanır)
SIMULATED_STOCK = {
    'Thinsulate TC2303': 340,
    'Akustik Elyaf':     180,
    'PE Formülasyon':    95,
    'Bant A150':         220,
}

def execute_action(intent: str, entities: dict, original_text: str) -> dict:
    urun   = entities.get('urun',    'Bilinmeyen Ürün')
    miktar = entities.get('miktar',  0)
    birim  = entities.get('birim',   'adet')
    blok   = entities.get('blok',    'A')
    sip_no = entities.get('siparis_no', '')
    firma  = entities.get('firma',   'Bilinmiyor')
    ir_no  = gen_no('IR')
    hrk_no = gen_no('HRK')

    if intent == 'stogu_gir':
        # Simüle stok güncelleme
        SIMULATED_STOCK[urun] = SIMULATED_STOCK.get(urun, 0) + int(miktar)
        return {
            'success': True,
            'emoji':   '📦',
            'baslik':  'Stok Girişi Yapıldı',
            'mesaj':   f'{int(miktar)} {birim} {urun} depoya kabul edildi → Blok {blok}',
            'detay':   f'İrsaliye No  : {ir_no}\nÜrün         : {urun}\nMiktar       : {int(miktar)} {birim}\nBlok         : {blok}\nYeni Stok    : {SIMULATED_STOCK[urun]} {birim}',
        }

    elif intent == 'irsaliye_olustur':
        return {
            'success': True,
            'emoji':   '📄',
            'baslik':  'İrsaliye Oluşturuldu',
            'mesaj':   f'{urun} için {int(miktar)} {birim} sevk irsaliyesi → {ir_no}',
            'detay':   f'İrsaliye No  : {ir_no}\nÜrün         : {urun}\nMiktar       : {int(miktar)} {birim}\nFirma        : {firma}',
        }

    elif intent == 'stoktan_cikar':
        mevcut = SIMULATED_STOCK.get(urun, 999)
        SIMULATED_STOCK[urun] = max(0, mevcut - int(miktar))
        return {
            'success': True,
            'emoji':   '🚚',
            'baslik':  'Stok Çıkışı Yapıldı',
            'mesaj':   f'{int(miktar)} {birim} {urun} stoktan çıkarıldı → {hrk_no}',
            'detay':   f'Hareket No   : {hrk_no}\nÜrün         : {urun}\nÇıkan Miktar : {int(miktar)} {birim}\nKalan Stok   : {SIMULATED_STOCK[urun]} {birim}',
        }

    elif intent == 'stok_sorgu':
        mevcut = SIMULATED_STOCK.get(urun, 'Bilinmiyor')
        return {
            'success': True,
            'emoji':   '🔍',
            'baslik':  'Stok Sorgulandı',
            'mesaj':   f'{urun} mevcut stok: {mevcut} {birim}',
            'detay':   f'Ürün         : {urun}\nMevcut Stok  : {mevcut} {birim}\nSon Güncelleme: {datetime.datetime.now().strftime("%d.%m.%Y %H:%M")}',
        }

    elif intent == 'siparis_kapat':
        return {
            'success': True,
            'emoji':   '✅',
            'baslik':  'Sipariş Kapatıldı',
            'mesaj':   f'{sip_no or urun} tamamlandı olarak işaretlendi',
            'detay':   f'Sipariş No   : {sip_no or "Belirtilmemiş"}\nDurum        : Tamamlandı\nKapanış      : {datetime.datetime.now().strftime("%d.%m.%Y %H:%M")}',
        }

    elif intent == 'siparis_olustur':
        yeni_sip = gen_no('SIP')
        return {
            'success': True,
            'emoji':   '🛒',
            'baslik':  'Sipariş Oluşturuldu',
            'mesaj':   f'{urun} için yeni sipariş → {yeni_sip}',
            'detay':   f'Sipariş No   : {yeni_sip}\nÜrün         : {urun}\nMiktar       : {int(miktar)} {birim}\nFirma        : {firma}',
        }

    else:
        return {
            'success': False,
            'emoji':   'ℹ️',
            'baslik':  'Bilgi Mesajı',
            'mesaj':   'Spesifik bir depo komutu tespit edilemedi.',
            'detay':   f'Orijinal mesaj: {original_text[:100]}...',
        }


# ──────────────────────────────────────────────
#  LOG YAZICI
# ──────────────────────────────────────────────

def write_log(source: str, intent: str, entities: dict, result: dict):
    entry = {
        'timestamp': datetime.datetime.now().isoformat(),
        'source':    source,
        'intent':    intent,
        'entities':  entities,
        'baslik':    result['baslik'],
        'mesaj':     result['mesaj'],
        'success':   result['success'],
    }
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(json.dumps(entry, ensure_ascii=False) + '\n')

    # Rapor dosyasına da ekle (okunabilir format)
    timestamp = datetime.datetime.now().strftime('%d.%m.%Y %H:%M:%S')
    with open(REPORT_FILE, 'a', encoding='utf-8') as f:
        f.write(f"\n{'='*60}\n")
        f.write(f"{result['emoji']}  {result['baslik']}  [{timestamp}]\n")
        f.write(f"{'-'*60}\n")
        f.write(f"Kaynak : {source}\n")
        f.write(f"{result['detay']}\n")


# ──────────────────────────────────────────────
#  MESAJ İŞLEME PIPELINE
# ──────────────────────────────────────────────

def process_message(text: str, source: str = 'manuel') -> dict:
    """Ana işleme hattı — mesajı okur, anlar, işler, raporlar."""
    ts = datetime.datetime.now().strftime('%H:%M:%S')

    print(f"\n{C.CYAN}{'-'*62}{C.RESET}")
    print(f"{C.BOLD}{C.WHITE}[YENI MESAJ] {C.RESET}  {C.DIM}[{ts}] Kaynak: {source}{C.RESET}")
    print(f"{C.DIM}{'-'*62}{C.RESET}")
    # Ilk 3 satiri goster
    preview = '\n'.join(text.strip().split('\n')[:3])
    print(f"{C.DIM}{preview[:180]}{C.RESET}")

    # ── ADIM 1: Okuma ──
    print(f"\n  {C.YELLOW}🔍 [1/4] Mesaj okunuyor...{C.RESET}")
    time.sleep(0.3)
    word_count = len(text.split())
    print(f"       {C.DIM}→ {len(text)} karakter, {word_count} kelime{C.RESET}")

    # ── ADIM 2: Anlama ──
    print(f"  {C.YELLOW}🧠 [2/4] Anlıyorum...{C.RESET}")
    time.sleep(0.4)
    intent   = detect_intent(text)
    entities = extract_entities(text)

    intent_label = {
        'stogu_gir':        '📦 Stok Girişi',
        'irsaliye_olustur': '📄 İrsaliye Oluşturma',
        'stoktan_cikar':    '🚚 Stok Çıkışı',
        'stok_sorgu':       '🔍 Stok Sorgulama',
        'siparis_kapat':    '✅ Sipariş Kapatma',
        'siparis_olustur':  '🛒 Sipariş Oluşturma',
        'genel_bilgi':      'ℹ️  Genel Bilgi',
    }.get(intent, intent)

    print(f"       {C.BLUE}Intent  : {intent_label}{C.RESET}")
    if entities.get('urun'):    print(f"       {C.BLUE}Ürün    : {entities['urun']}{C.RESET}")
    if entities.get('miktar'):  print(f"       {C.BLUE}Miktar  : {entities['miktar']} {entities.get('birim','adet')}{C.RESET}")
    if entities.get('siparis_no'): print(f"       {C.BLUE}Sipariş : {entities['siparis_no']}{C.RESET}")
    if entities.get('firma'):   print(f"       {C.BLUE}Firma   : {entities['firma']}{C.RESET}")
    if entities.get('blok'):    print(f"       {C.BLUE}Blok    : {entities['blok']}{C.RESET}")

    # ── ADIM 3: İşlem ──
    print(f"  {C.YELLOW}⚙️  [3/4] İşlemi yapıyorum...{C.RESET}")
    time.sleep(0.6)
    result = execute_action(intent, entities, text)

    # ── ADIM 4: Rapor ──
    print(f"  {C.YELLOW}📢 [4/4] Rapor ediyorum...{C.RESET}")
    time.sleep(0.2)

    if result['success']:
        print(f"\n{C.GREEN}{C.BOLD}  [TAMAMLANDI] {result['baslik'].upper()}{C.RESET}")
        print(f"{C.GREEN}  {'-'*50}{C.RESET}")
        for line in result['detay'].split('\n'):
            print(f"{C.GREEN}  {line}{C.RESET}")
    else:
        print(f"\n{C.MAGENTA}  [BILGI] {result['baslik']}{C.RESET}")
        print(f"{C.DIM}  {result['mesaj']}{C.RESET}")

    # Log kaydet
    write_log(source, intent, entities, result)

    return result


# ──────────────────────────────────────────────
#  INBOX KLASÖRÜ İZLEYİCİ
# ──────────────────────────────────────────────

def watch_inbox():
    INBOX_DIR.mkdir(exist_ok=True)
    DONE_DIR.mkdir(exist_ok=True)
    processed = set()

    C.enable()
    print(f"\n{C.GREEN}{C.BOLD}")
    print("  +================================================+")
    print("  |       DEPO AI AJANI BASLADI                    |")
    print("  |       Gelen kutusu izleniyor...                |")
    print("  +================================================+")
    print(f"{C.RESET}")
    print(f"  {C.CYAN}[KLASOR] inbox : {INBOX_DIR.absolute()}{C.RESET}")
    print(f"  {C.CYAN}[LOG]          : {LOG_FILE.absolute()}{C.RESET}")
    print(f"  {C.CYAN}[RAPOR]        : {REPORT_FILE.absolute()}{C.RESET}")
    print(f"\n  {C.DIM}Mesaj gondermek icin '{INBOX_DIR}' klasorune")
    print(f"  herhangi bir .txt dosyasi birakin.{C.RESET}")
    print(f"\n  {C.DIM}Cikis icin Ctrl+C{C.RESET}\n")
    print(f"  {C.YELLOW}{'-'*54}{C.RESET}")
    print(f"  {C.DIM}Bekleniyor...{C.RESET}")

    try:
        while True:
            # Yeni .txt dosyaları ara
            for filepath in sorted(INBOX_DIR.glob("*.txt")):
                if filepath.name not in processed:
                    processed.add(filepath.name)

                    try:
                        text = filepath.read_text(encoding='utf-8', errors='ignore').strip()
                        if not text:
                            continue

                        process_message(text, source=filepath.name)

                        # Islenen dosyayi tasi
                        dest = DONE_DIR / filepath.name
                        shutil.move(str(filepath), str(dest))
                        print(f"\n  {C.DIM}[TAMAM] Dosya islendi: inbox/islendi/{filepath.name}{C.RESET}")

                    except Exception as ex:
                        print(f"\n  {C.RED}[HATA] ({filepath.name}): {ex}{C.RESET}")

                    print(f"\n  {C.YELLOW}{'-'*54}{C.RESET}")
                    print(f"  {C.DIM}Bekleniyor...{C.RESET}")

            time.sleep(2)  # Her 2 saniyede bir kontrol

    except KeyboardInterrupt:
        print(f"\n\n{C.YELLOW}  Ajan durduruldu. Gorusmek uzere!{C.RESET}\n")
        sys.exit(0)


# ──────────────────────────────────────────────
#  GİRİŞ NOKTASI
# ──────────────────────────────────────────────

if __name__ == '__main__':
    # Eğer komut satırından metin verilmişse direkt işle
    if len(sys.argv) > 1:
        text = ' '.join(sys.argv[1:])
        C.enable()
        result = process_message(text, source='komut_satiri')
        sys.exit(0 if result['success'] else 1)

    # Aksi halde inbox klasörünü izle
    watch_inbox()

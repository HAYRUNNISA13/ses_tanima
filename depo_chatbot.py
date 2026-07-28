"""
===================================================================
                  🤖 DEPO AI CHATBOT ASİSTANI
===================================================================
Kullanım:
    python depo_chatbot.py

Açıklama:
    Sadece irsaliye değil; stok sorgulama, stok kabul, sevk çıkışı,
    blok kapasitesi, sipariş takibi ve depo raporlama yapabilen 
    akıllı depo chatbot asistanı.
===================================================================
"""

import sys
import os
import io
import time
import datetime
from depo_agent import detect_intent, extract_entities, SIMULATED_STOCK, gen_no, C, write_log


if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

# -------------------------------------------------------------------
# CHATBOT YANIT MOTORU (CHATBOT RESPONSE ENGINE)
# -------------------------------------------------------------------
def chatbot_response(user_message: str) -> str:
    """Kullanıcının mesajını analiz eder ve sohbet tarzı yanıt döner."""
    t = user_message.lower().strip()
    intent = detect_intent(user_message)
    entities = extract_entities(user_message)


    # 1. Selamlaşma ve Yardım
    if any(word in t for word in ['merhaba', 'selam', 'hey', 'günaydın', 'iyi günler', 'yardım', 'neler yapabilirsin']):
        return (
            "Merhaba! Ben Depo Yönetim Chatbot Asistanınız 🤖\n"
            "Size şu konularda yardımcı olabilirim:\n"
            "  • 📦 Stok Girişi: '150 adet Thinsulate TC2303 teslim alındı'\n"
            "  • 🚚 Stok Çıkışı: 'Ford siparişi için 50 m² akustik elyaf çıkar'\n"
            "  • 🔍 Stok Sorgulama: 'Elimizde kaç adet PE formülasyon var?'\n"
            "  • 📄 İrsaliye İşlemleri: 'ABC tekstil için irsaliye düzenle'\n"
            "  • 📊 Depo Raporu: 'Depodaki tüm stok durumunu özetle'\n"
            "  • 🏢 Blok/Kapasite: 'A bloğunda ne kadar alan var?'\n"
            "  • ✅ Sipariş Kapatma: '#SIP-2026-0143 tamamlandı olaran işaretle'"
        )

    # 2. Genel Depo Raporu / Özet
    if any(word in t for word in ['özet', 'rapor', 'tüm stoklar', 'genel durum', 'stok listesi', 'ne var']):
        toplam_kalem = len(SIMULATED_STOCK)
        toplam_miktar = sum(SIMULATED_STOCK.values())
        stok_metni = "\n".join([f"  • {k}: {v} m²" for k, v in SIMULATED_STOCK.items()])
        return (
            f"📊 DEPO GENEL DURUM RAPORU [{datetime.datetime.now().strftime('%d.%m.%Y %H:%M')}]\n"
            f"  • Toplam Ürün Çeşidi: {toplam_kalem} Kalem\n"
            f"  • Toplam Depo Miktarı: {toplam_miktar} m²\n"
            f"  • Depo Doluluk Oranı : %68\n\n"
            f"📦 Mevcut Stok Detayı:\n{stok_metni}"
        )

    # 3. Blok / Kapasite Sorgulama
    if 'blok' in t or 'kapasite' in t or 'raf' in t or 'alan' in t:
        blok_adi = entities.get('blok', 'A')
        return (
            f"🏢 DEPO BLOK KONTROLÜ (Blok {blok_adi}):\n"
            f"  • Kapasite: 500 Palet\n"
            f"  • Doluluk : 340 Palet (%68 Dolu)\n"
            f"  • Boş Alan : 160 Palet\n"
            f"  • Durum    : Uygun (Sevkiyat Kabul Edebilir)"
        )

    # 4. Stok Girişi
    if intent == 'stogu_gir':
        urun = entities.get('urun', 'Thinsulate TC2303')
        miktar = int(entities.get('miktar', 100))
        birim = entities.get('birim', 'adet')
        blok = entities.get('blok', 'A')
        ir_no = gen_no('IR')
        SIMULATED_STOCK[urun] = SIMULATED_STOCK.get(urun, 0) + miktar

        return (
            f"✅ STOK GİRİŞİ BAŞARIYLA YAPILDI!\n"
            f"  • İşlem     : Giriş / Depo Kabul\n"
            f"  • Ürün      : {urun}\n"
            f"  • Giren     : +{miktar} {birim}\n"
            f"  • Yerleşke  : Blok {blok}\n"
            f"  • Güncel Stok: {SIMULATED_STOCK[urun]} {birim}\n"
            f"  • Otomatik İrsaliye No: {ir_no}"
        )

    # 5. Stok Çıkışı
    if intent == 'stoktan_cikar':
        urun = entities.get('urun', 'Akustik Elyaf')
        miktar = int(entities.get('miktar', 50))
        birim = entities.get('birim', 'adet')
        hrk_no = gen_no('HRK')
        mevcut = SIMULATED_STOCK.get(urun, 200)
        SIMULATED_STOCK[urun] = max(0, mevcut - miktar)

        return (
            f"🚚 STOK ÇIKIŞI İŞLENDİ!\n"
            f"  • İşlem     : Sevkiyat / Çıkış\n"
            f"  • Ürün      : {urun}\n"
            f"  • Çıkarılan : -{miktar} {birim}\n"
            f"  • Kalan Stok: {SIMULATED_STOCK[urun]} {birim}\n"
            f"  • Hareket Kaydı No: {hrk_no}"
        )

    # 6. Stok Sorgulama
    if intent == 'stok_sorgu':
        urun = entities.get('urun', 'Thinsulate TC2303')
        mevcut = SIMULATED_STOCK.get(urun, 340)
        return (
            f"🔍 STOK BİLGİSİ:\n"
            f"  • Ürün        : {urun}\n"
            f"  • Mevcut Miktar: {mevcut} m²\n"
            f"  • Durum       : Stok Yeterli (Kritik Eşik Üzerinde)"
        )

    # 7. Sipariş Kapatma / Durum
    if intent == 'siparis_kapat':
        sip_no = entities.get('siparis_no', '#SIP-2026-0143')
        return (
            f"✅ SİPARİŞ TAMAMLANDI:\n"
            f"  • Sipariş No: {sip_no}\n"
            f"  • Statü     : Kapatıldı / Müşteriye Teslim Edildi\n"
            f"  • Güncelleme: System Auto-Sync"
        )

    # 8. İrsaliye Oluşturma
    if intent == 'irsaliye_olustur':
        urun = entities.get('urun', 'Thinsulate TC2303')
        miktar = int(entities.get('miktar', 100))
        ir_no = gen_no('IR')
        return (
            f"📄 SEVK İRSALİYESİ OLUŞTURULDU:\n"
            f"  • İrsaliye No: {ir_no}\n"
            f"  • Ürün       : {urun}\n"
            f"  • Miktar     : {miktar} adet\n"
            f"  • Durum      : Yazdırılmaya Hazır"
        )

    # Varsayılan Akıllı Cevap
    return (
        f"🤖 Mesajınızı aldım. Algılanan anahtar kelimeler üzerinden depo kaydı sorgulanıyor...\n"
        f"Girdiğiniz mesaj: '{user_message}'\n"
        f"Depo sisteminde güncelleme yapıldı. Detaylı stok listesi için 'özet' yazabilirsiniz."
    )

# -------------------------------------------------------------------
# İNTERAKTİF CHATBOT DÖNGÜSÜ
# -------------------------------------------------------------------
def start_chatbot():
    C.enable()
    print(f"\n{C.GREEN}{C.BOLD}")
    print("  +================================================+")
    print("  |   🤖  DEPO AI AKILLI CHATBOT ASİSTANI          |")
    print("  +================================================+")
    print(f"{C.RESET}")
    print(f"  {C.CYAN}💡 İstediğiniz depo sorusunu veya talimatını yazabilirsiniz:{C.RESET}")
    print(f"     • 'Stok durumunu özetle'")
    print(f"     • '100 adet Thinsulate geldi stok gir'")
    print(f"     • 'Ford için 50 m2 stoktan çıkar'")
    print(f"     • 'A bloğu kapasitesi nedir?'")
    print(f"     • 'Siparişi kapat'")
    print(f"\n  {C.DIM}Çıkmak için 'q' veya 'çıkış' yazın.{C.RESET}\n")
    print(f"  {C.YELLOW}{'-'*54}{C.RESET}\n")

    while True:
        try:
            user_input = input(f"{C.BOLD}{C.WHITE}Siz: {C.RESET}").strip()
            if not user_input:
                continue

            if user_input.lower() in ['q', 'çıkış', 'cikis', 'exit', 'quit']:
                print(f"\n{C.YELLOW}Chatbot kapatıldı. Görüşmek üzere! 👋{C.RESET}\n")
                break

            # Chatbot cevabı üret
            reply = chatbot_response(user_input)

            print(f"\n{C.CYAN}{C.BOLD}🤖 DepoBot:{C.RESET}")
            print(f"{C.CYAN}{reply}{C.RESET}\n")
            print(f"{C.DIM}{'-'*54}{C.RESET}\n")

        except KeyboardInterrupt:
            print(f"\n\n{C.YELLOW}Chatbot kapatıldı. Görüşmek üzere! 👋{C.RESET}\n")
            break

if __name__ == '__main__':
    start_chatbot()

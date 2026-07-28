"""
demo_erp.py - Türkçe ERP ve Stok Yönetimi Sesli Asistan Demosu
Türkçe Komutlar: 'İrsaliye Oluştur', 'Stoğu Gir', 'Stoktan Çıkar', 'Stok Durumu', 'Fatura Kes', 'Durdur'
"""

import sys
import random
import torch
from predict import load_model, record_and_predict

# Simüle Edilmiş ERP Veritabanı State
erp_state = {
    "stok_miktari": 1250,
    "son_irsaliye": "IRS-2026-004100",
    "son_fatura": "FAT-2026-008900"
}

COMMAND_DISPLAY_NAMES = {
    "irsaliye_olustur": "İRSALİYE OLUŞTUR",
    "stogu_gir": "STOĞU GİR",
    "stoktan_cikar": "STOKTAN ÇIKAR",
    "stok_durumu": "STOK DURUMU",
    "fatura_kes": "FATURA KES",
    "durdur": "DURDUR"
}

def execute_erp_action(command_key, confidence):
    """Algılanan sesli komuta göre ERP / Stok veritabanı eylemini tetikler."""
    display_name = COMMAND_DISPLAY_NAMES.get(command_key, command_key.upper())
    print(f"\n[ SESLİ KOMUT ALGILANDI ]: {display_name} (Doğruluk: %{confidence*100:.1f})")
    print("-" * 55)

    if command_key == "irsaliye_olustur":
        new_num = f"IRS-2026-{random.randint(1000, 9999)}"
        erp_state["son_irsaliye"] = new_num
        print(f"📄 ERP İŞLEMİ: Yeni Sevkiyat İrsaliyesi Oluşturuldu!")
        print(f"   -> İrsaliye No : {new_num}")
        print(f"   -> Durum       : Onay Bekliyor (Depo Çıkışına Hazır)")

    elif command_key == "stogu_gir":
        eklenen = random.choice([50, 100, 200, 500])
        erp_state["stok_miktari"] += eklenen
        print(f"📥 ERP İŞLEMİ: Stok Girişi Tamamlandı!")
        print(f"   -> Eklenen Miktar: +{eklenen} Adet")
        print(f"   -> Güncel Stok   : {erp_state['stok_miktari']} Adet")

    elif command_key == "stoktan_cikar":
        cikarilan = random.choice([20, 50, 100])
        erp_state["stok_miktari"] = max(0, erp_state["stok_miktari"] - cikarilan)
        print(f"📤 ERP İŞLEMİ: Stok Çıkışı Yapıldı!")
        print(f"   -> Düşülen Miktar: -{cikarilan} Adet")
        print(f"   -> Kalan Stok    : {erp_state['stok_miktari']} Adet")

    elif command_key == "stok_durumu":
        print(f"📊 ERP İŞLEMİ: Anlık Stok Sorgulama")
        print(f"   -> Ana Depo Stok : {erp_state['stok_miktari']} Adet")
        print(f"   -> Kritik Seviye : NORMALE YAKIN (Eşik: 200)")

    elif command_key == "fatura_kes":
        new_fat = f"FAT-2026-{random.randint(1000, 9999)}"
        erp_state["son_fatura"] = new_fat
        print(f"🧾 ERP İŞLEMİ: E-Fatura Düzenlendi!")
        print(f"   -> Fatura No   : {new_fat}")
        print(f"   -> GİB Entegrasyon: Gönderildi (Başarılı)")

    elif command_key == "durdur":
        print(f"⏹️ ERP İŞLEMİ: İşlem Kullanıcı Tarafından İptal Edildi / Durduruldu.")

    print("-" * 55)

def main():
    print("=" * 65)
    print("      TÜRKÇE ERP VE STOK YÖNETİMİ SESLİ ASİSTAN DEMOSU")
    print("=" * 65)
    print("Desteklenen Türkçe Sesli Komutlar:")
    print("  1. 'İrsaliye Oluştur'")
    print("  2. 'Stoğu Gir'")
    print("  3. 'Stoktan Çıkar'")
    print("  4. 'Stok Durumu'")
    print("  5. 'Fatura Kes'")
    print("  6. 'Durdur'")
    print("=" * 65)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, idx_to_label = load_model(checkpoint_path="model_tr.pth", device=device)

    while True:
        try:
            print("\n-> Mikrofondan komut vermek için ENTER'a basın (Çıkış: Ctrl+C)...")
            input()

            label, conf = record_and_predict(model, idx_to_label, device=device, duration=3.5)

            execute_erp_action(label, conf)

        except KeyboardInterrupt:
            print("\n\nTürkçe ERP Asistanı Kapatıldı.")
            sys.exit(0)

if __name__ == "__main__":
    main()

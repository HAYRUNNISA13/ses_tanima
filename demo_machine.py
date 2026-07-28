"""
demo_machine.py - Sesli Komutlarla Makine Kontrol Demosu
Modelden gelen komutlara göre ("go", "stop", "on", "off") makine durumunu değiştirir.
"""

import sys
import torch
from predict import load_model, record_and_predict

def main():
    print("=" * 60)
    print("   SESLİ KOMUT İLE MAKİNE KONTROL DEMOSU (Voice Machine Demo)")
    print("=" * 60)
    print("Desteklenen Komutlar:")
    print("  - 'GO' / 'ON'   -> Makineyi Başlat (RUNNING)")
    print("  - 'STOP'        -> Makineyi Durdur (STOPPED)")
    print("  - 'OFF'         -> Makineyi Kapat (POWER OFF)")
    print("  - Ctrl+C        -> Demodan Çıkış")
    print("=" * 60)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, idx_to_label = load_model(checkpoint_path="model.pth", device=device)

    machine_state = "BEKLİYOR (IDLE)"

    while True:
        try:
            print(f"\nMevcut Makine Durumu: [{machine_state}]")
            input("\n-> Mikrofona konuşmak için ENTER'a basın (veya Çıkmak için Ctrl+C)... ")

            label, conf = record_and_predict(model, idx_to_label, device=device, duration=1.0)

            # Komuta göre makine durumunu güncelle
            if label in ["go", "on"]:
                machine_state = "▶️ ÇALIŞIYOR (RUNNING)"
                print(f"⚙️ MAKİNE SİNYALİ: BAŞLATILDI! [Komut: {label.upper()} - Güven: %{conf*100:.1f}]")
            elif label == "stop":
                machine_state = "⏹️ DURDURULDU (STOPPED)"
                print(f"🛑 MAKİNE SİNYALİ: DURDURULDU! [Komut: STOP - Güven: %{conf*100:.1f}]")
            elif label == "off":
                machine_state = "🔴 KAPATILDI (POWER OFF)"
                print(f"🔌 MAKİNE SİNYALİ: GÜÇ KESİLDİ! [Komut: OFF - Güven: %{conf*100:.1f}]")
            else:
                print(f"ℹ️ Algılanan Komut ({label.upper()}) makine durumunu değiştirmedi.")

        except KeyboardInterrupt:
            print("\n\nDemo sonlandırıldı.")
            sys.exit(0)

if __name__ == "__main__":
    main()

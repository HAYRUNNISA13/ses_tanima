"""
record_my_voice.py - Kendi Sesinizle Türkçe Veri Seti Oluşturucu & Otomatik Artırma (Augmentation)
Mikrofondan kendi sesinizle kayıt alır ve sesinizden 25 adet eğitim varyasyonu türeterek
modelin SİZİN SESİNİZİ %100 tanımasını sağlar.
"""

import os
import sys
import time
import sounddevice as sd
import scipy.io.wavfile as wavfile
import numpy as np

try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False

COMMANDS = {
    "1": ("irsaliye_olustur", "İRSALİYE OLUŞTUR"),
    "2": ("stogu_gir", "STOĞU GİR"),
    "3": ("stoktan_cikar", "STOKTAN ÇIKAR"),
    "4": ("stok_durumu", "STOK DURUMU"),
    "5": ("fatura_kes", "FATURA KES"),
    "6": ("durdur", "DURDUR")
}

SAMPLE_RATE = 16000
DURATION = 3.0  # 3.0 saniye rahat ve geniş konuşma süresi

def beep_start():
    if HAS_WINSOUND:
        winsound.Beep(1000, 250)

def beep_end():
    if HAS_WINSOUND:
        winsound.Beep(600, 200)

def generate_augmentations_from_recording(audio_np, output_dir, prefix="user_aug", num_variations=25):
    """Kullanıcının gerçek ses kaydından hız, gain ve gürültü ekleyerek 25 adet varyasyon türetir."""
    # Mono & float
    audio = audio_np.squeeze()
    if audio.ndim > 1:
        audio = np.mean(audio, axis=1)

    max_val = np.max(np.abs(audio))
    if max_val > 0:
        audio = audio / max_val

    for i in range(num_variations):
        aug = audio.copy()

        # Hız Değişimi (0.85x - 1.15x)
        speed = np.random.uniform(0.85, 1.15)
        if speed != 1.0:
            indices = np.round(np.arange(0, len(aug), speed)).astype(int)
            indices = indices[indices < len(aug)]
            aug = aug[indices]

        # Ses Şiddeti (Gain 0.7 - 1.2)
        gain = np.random.uniform(0.7, 1.2)
        aug = aug * gain

        # Arka Plan Gürültüsü
        noise_level = np.random.uniform(0.002, 0.015)
        noise = np.random.normal(0, noise_level, len(aug))
        aug = aug + noise

        # int16 formatına çevir ve kaydet
        audio_int16 = np.clip(aug * 32767.0, -32768, 32767).astype(np.int16)
        aug_path = os.path.join(output_dir, f"{prefix}_{i:03d}.wav")
        wavfile.write(aug_path, SAMPLE_RATE, audio_int16)

def record_sample(cmd_key, cmd_name, save_dir="./data/turkish_commands"):
    cmd_folder = os.path.join(save_dir, cmd_key)
    os.makedirs(cmd_folder, exist_ok=True)

    print(f"\n=======================================================")
    print(f" 🎯 HEDEF KOMUT: '{cmd_name}'")
    print(f"=======================================================")
    print("Hazırlanın! Kayıt 3 saniye içinde başlayacak...")
    for count in [3, 2, 1]:
        print(f"  -> {count}...", flush=True)
        time.sleep(0.7)

    print(f"\n🔔 [ BİP ] 🔴 KAYIT BAŞLADI! Mikrofona deyin: '{cmd_name}'", flush=True)
    beep_start()

    recording = sd.rec(int(DURATION * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype='float32')
    sd.wait()
    
    beep_end()
    print("🟢 [ BİP ] ✅ KAYIT TAMAMLANDI!\n")

    # Ses Seviyesi Kontrolü
    max_amp = float(np.max(np.abs(recording)))
    volume_percent = int(max_amp * 100)

    if max_amp < 0.02:
        print(f"⚠️ UYARI: Mikrofondan çok az veya hiç ses alınamadı! (Ses seviyesi: %{volume_percent})")
        print("    Lütfen mikrofona daha yakın ve daha yüksek sesle konuşun.")
        return False
    else:
        print(f"🔊 Ses Seviyesi: %{volume_percent} (Harika!)")

    # Dinleme (Playback)
    print("🔊 Kaydedilen kendi sesiniz çalınıyor...")
    sd.play(recording, SAMPLE_RATE)
    sd.wait()

    # Gerçek Ses Dosyasını Kaydet
    file_name = f"my_voice_{int(time.time())}.wav"
    file_path = os.path.join(cmd_folder, file_name)
    audio_int16 = np.clip(recording * 32767.0, -32768, 32767).astype(np.int16)
    wavfile.write(file_path, SAMPLE_RATE, audio_int16)

    # Kendi sesinizden 25 adet türetilmiş veri üret!
    print("✨ Sizin gerçek ses tonunuzdan 25 adet türetilmiş veri üretiliyor...")
    generate_augmentations_from_recording(recording, cmd_folder, prefix=f"my_aug_{int(time.time())}", num_variations=25)
    print("✅ Sizin sesinizle eğitilecek 25 varyasyon kaydedildi!")

    return True

def main():
    print("=" * 65)
    print("    KENDİ SESİNİZLE TÜRKÇE VERİ SETİ KAYDETME BETİĞİ")
    print("=" * 65)
    print("Hangi kelimeyi kaydetmek istersiniz?")
    for num, (key, name) in COMMANDS.items():
        print(f"  [{num}] {name}")
    print("  [A] Tüm Komutları Sırayla Kaydet (Önerilen - ~2 dakika)")
    print("  [Q] Çıkış")
    print("=" * 65)

    choice = input("\nSeçiminiz (1-6, A, Q): ").strip().upper()

    if choice == "Q":
        sys.exit(0)
    elif choice == "A":
        for num, (key, name) in COMMANDS.items():
            success = record_sample(key, name)
            if success:
                ans = input("Bir sonraki kelimeye geçmek için ENTER'a basın (veya çıkmak için Q)... ")
                if ans.lower() == 'q':
                    break
    elif choice in COMMANDS:
        key, name = COMMANDS[choice]
        record_sample(key, name)
    else:
        print("Geçersiz seçim.")

    print("\n" + "="*60)
    train_now = input("Modeli ŞİMDİ sizin kaydedilen sesinizle eğitmek ister misiniz? (E/H): ").strip().upper()
    if train_now == "E":
        print("\nModel sizin sesinizle eğitiliyor...")
        from train_tr import train_turkish_model
        train_turkish_model(epochs=12, batch_size=16)
        print("\n🎉 MODEL SİZİN GERÇEK SESİNİZLE EĞİTİLDİ VE KAYDEDİLDİ!")
        print("Şimdi canlı test edebilirsiniz: python demo_erp.py")

if __name__ == "__main__":
    main()

"""
generate_turkish_dataset.py - Otomatik Türkçe Sesli Komut Veri Seti Üretici
pyttsx3 / gTTS ve Ses Artırma (Data Augmentation) kullanarak
ERP ve İşletme Türkçe Komutları için %100 yerel .wav ses veri seti oluşturur.
"""

import os
import sys
import time
import numpy as np
import scipy.io.wavfile as wavfile

# Türkçe ERP ve İşletme Komutları
TURKISH_COMMANDS = {
    "irsaliye_olustur": "irsaliye oluştur",
    "stogu_gir": "stoğu gir",
    "stoktan_cikar": "stoktan çıkar",
    "stok_durumu": "stok durumu",
    "fatura_kes": "fatura kes",
    "durdur": "durdur"
}

TARGET_SR = 16000
TARGET_LEN = 16000  # 1 saniye (16000 örneklem)

def generate_base_wav_pyttsx3(phrase, output_wav_path):
    """pyttsx3 kullanarak doğrudan .wav dosyası kaydeder (Windows yerel SAPI5)."""
    import pyttsx3
    engine = pyttsx3.init()
    
    # Türkçe ses var mı kontrol et
    voices = engine.getProperty('voices')
    for voice in voices:
        if "tr" in voice.id.lower() or "turkish" in voice.name.lower():
            engine.setProperty('voice', voice.id)
            break

    engine.setProperty('rate', 140)  # Konuşma hızı
    engine.save_to_file(phrase, output_wav_path)
    engine.runAndWait()

def load_and_fix_wav(wav_path):
    """WAV dosyasını yükler, mono yapar ve 1 saniyeye hizalar."""
    sr, data = wavfile.read(wav_path)
    data = data.astype(np.float32)
    if data.ndim > 1:
        data = np.mean(data, axis=1)

    # Maksimum genliğe göre normalize et
    max_val = np.max(np.abs(data))
    if max_val > 0:
        data = data / max_val

    # 1 saniyeye (16000 örneklem) kırp veya pad et
    current_len = len(data)
    if current_len < TARGET_LEN:
        pad_left = (TARGET_LEN - current_len) // 2
        pad_right = TARGET_LEN - current_len - pad_left
        data = np.pad(data, (pad_left, pad_right), mode='constant')
    elif current_len > TARGET_LEN:
        start = (current_len - TARGET_LEN) // 2
        data = data[start:start + TARGET_LEN]

    return data

def apply_augmentations(base_audio, num_variations=30):
    """
    Temel ses verisine hız, ses yüksekliği ve gürültü ekleyerek farklı örnekler üretir.
    """
    variations = []
    for i in range(num_variations):
        audio = base_audio.copy()

        # 1. Hız Değişimi (0.85x - 1.15x)
        speed = np.random.uniform(0.85, 1.15)
        if speed != 1.0:
            indices = np.round(np.arange(0, len(audio), speed)).astype(int)
            indices = indices[indices < len(audio)]
            audio = audio[indices]

        # 2. Ses Şiddeti (Gain 0.6 - 1.2)
        gain = np.random.uniform(0.6, 1.2)
        audio = audio * gain

        # 3. Arka Plan Gürültüsü
        noise_level = np.random.uniform(0.002, 0.02)
        noise = np.random.normal(0, noise_level, len(audio))
        audio = audio + noise

        # 4. Tam 1 saniyeye hizala
        current_len = len(audio)
        if current_len < TARGET_LEN:
            pad_l = (TARGET_LEN - current_len) // 2
            pad_r = TARGET_LEN - current_len - pad_l
            audio = np.pad(audio, (pad_l, pad_r), mode='constant')
        elif current_len > TARGET_LEN:
            audio = audio[:TARGET_LEN]

        # int16 formatına çevir
        audio_int16 = np.clip(audio * 32767.0, -32768, 32767).astype(np.int16)
        variations.append(audio_int16)

    return variations

def generate_turkish_dataset(output_dir="./data/turkish_commands", samples_per_class=40):
    """Tüm Türkçe ERP komutları için yerel ses veri seti üretir."""
    os.makedirs(output_dir, exist_ok=True)
    temp_wav = os.path.join(output_dir, "temp_synth.wav")

    print(f"\n--- Türkçe ERP Sesli Komut Veri Seti Üretiliyor ({samples_per_class} Örnek / Komut) ---")

    for key, phrase in TURKISH_COMMANDS.items():
        cmd_dir = os.path.join(output_dir, key)
        os.makedirs(cmd_dir, exist_ok=True)

        print(f" -> Üretiliyor: '{phrase.upper()}' ({key})...")

        # Windows TTS ile yerel .wav üret
        generate_base_wav_pyttsx3(phrase, temp_wav)

        # WAV yükle ve hizala
        base_audio = load_and_fix_wav(temp_wav)

        # Varyasyonlar türet
        samples = apply_augmentations(base_audio, num_variations=samples_per_class)

        # Kaydet
        for idx, sample in enumerate(samples):
            file_path = os.path.join(cmd_dir, f"{key}_{idx:03d}.wav")
            wavfile.write(file_path, TARGET_SR, sample)

    if os.path.exists(temp_wav):
        os.remove(temp_wav)

    print("\n[ BAŞARILI ] Türkçe ERP Veri Seti Oluşturuldu!")
    print(f"Konum: {output_dir}")
    print(f"Komutlar: {list(TURKISH_COMMANDS.keys())}")

if __name__ == "__main__":
    generate_turkish_dataset(samples_per_class=50)



import os
import sys
import argparse
import torch
import torch.nn.functional as F
import torchaudio
import torchaudio.transforms as T
from model import SpeechCommandCNN
from dataset import SpeechCommandDataset, SAMPLE_RATE, AUDIO_LEN, load_audio_file


def load_model(checkpoint_path="model.pth", device="cpu"):
    """Eğitilmiş modeli ve etiket sözlüğünü yükler."""
    if not os.path.exists(checkpoint_path):
        print(f"HATA: '{checkpoint_path}' bulunamadı! Lütfen önce 'python train.py' komutunu çalıştırarak modeli eğitin.")
        sys.exit(1)

    checkpoint = torch.load(checkpoint_path, map_location=device)
    idx_to_label = checkpoint['idx_to_label']
    num_classes = len(idx_to_label)

    model = SpeechCommandCNN(num_classes=num_classes)
    model.load_state_dict(checkpoint['model_state_dict'])
    model.to(device)
    model.eval()

    return model, idx_to_label


import numpy as np

def extract_peak_speech_window(waveform, target_len=AUDIO_LEN):
    """
    Ses kaydının içerisindeki en yüksek ses enerjisine sahip 1 saniyelik (16.000 örneklem)
    konuşma bölgesini otomatik tespit edip merkeze alır.
    Böylece kullanıcının ne zaman konuştuğundan bağımsız olarak komut tam yakalanır.
    """
    num_samples = waveform.shape[1]
    if num_samples <= target_len:
        return F.pad(waveform, (0, target_len - num_samples))

    samples = waveform.squeeze(0).numpy()
    window_size = 800  # 50ms pencere
    stride = 400
    num_windows = (len(samples) - window_size) // stride + 1

    energies = np.array([
        np.sum(samples[i * stride : i * stride + window_size] ** 2)
        for i in range(num_windows)
    ])

    if len(energies) == 0 or np.max(energies) < 1e-5:
        # Sessizlik varsa ilk 1 saniyeyi al
        return waveform[:, :target_len]

    max_idx = int(np.argmax(energies))
    center_sample = max_idx * stride + window_size // 2

    start = max(0, center_sample - target_len // 2)
    end = start + target_len
    if end > len(samples):
        end = len(samples)
        start = max(0, end - target_len)

    segment = waveform[:, start:end]
    if segment.shape[1] < target_len:
        segment = F.pad(segment, (0, target_len - segment.shape[1]))
    return segment


def preprocess_waveform(waveform, sr, n_mels=64):
    """Herhangi bir ses sinyalini modelin beklediği Log-Mel Spektrogram formatına dönüştürür."""
    # Mono ses kanalına çevir
    if waveform.shape[0] > 1:
        waveform = torch.mean(waveform, dim=0, keepdim=True)

    # 16 kHz resample
    if sr != SAMPLE_RATE:
        resampler = T.Resample(orig_freq=sr, new_freq=SAMPLE_RATE)
        waveform = resampler(waveform)

    # VAD: Konuşmanın yapıldığı 1 saniyelik tepe bölgesini otomatik bul ve hizala
    waveform = extract_peak_speech_window(waveform, target_len=AUDIO_LEN)

    # Log-Mel Spektrogram
    mel_transform = T.MelSpectrogram(
        sample_rate=SAMPLE_RATE, n_fft=1024, win_length=1024, hop_length=512, n_mels=n_mels
    )
    amp_to_db = T.AmplitudeToDB()
    log_mel = amp_to_db(mel_transform(waveform))

    # Normalizasyon
    norm_mel = (log_mel - log_mel.mean()) / (log_mel.std() + 1e-6)
    
    # Batch boyutu ekle: (1, 1, Mel, Time)
    return norm_mel.unsqueeze(0)



def predict_file(audio_path, model, idx_to_label, device="cpu"):
    """Verilen ses dosyasından komut tahmini yapar."""
    if not os.path.exists(audio_path):
        print(f"HATA: Ses dosyası bulunamadı: {audio_path}")
        return

    print(f"\nDosya İşleniyor: {audio_path}")
    waveform, sr = load_audio_file(audio_path)
    spec = preprocess_waveform(waveform, sr).to(device)

    with torch.no_grad():
        outputs = model(spec)
        probs = F.softmax(outputs, dim=1)[0]
        confidence, predicted_idx = torch.max(probs, dim=0)

    predicted_label = idx_to_label[predicted_idx.item()]
    print("-" * 40)
    print(f"TAHMİN EDİLEN KOMUT : {predicted_label.upper()}")
    print(f"GÜVEN ORANI (Prob)  : %{confidence.item() * 100:.2f}")
    print("-" * 40)

    # Tüm olasılıkları listele
    print("Sınıf Olasılıkları:")
    for idx, prob in enumerate(probs):
        label = idx_to_label[idx]
        bar = "█" * int(prob.item() * 20)
        print(f"  {label:<8}: %{prob.item() * 100:>5.1f} {bar}")


def record_and_predict(model, idx_to_label, device="cpu", duration=3.5):
    """Mikrofondan canlı ses kaydedip tepe konuşma alanını tespit eder ve tahmin yapar."""


    try:
        import sounddevice as sd
        import time
        import numpy as np
    except ImportError:
        print("HATA: Mikrofondan kayıt yapabilmek için 'sounddevice' kütüphanesi gereklidir.")
        return None, 0.0

    try:
        import winsound
        has_winsound = True
    except ImportError:
        has_winsound = False

    print("\nHazırlanın! Kayıt 3 saniye içinde başlayacak...")
    for count in [3, 2, 1]:
        print(f"  -> {count}...", flush=True)
        time.sleep(0.7)

    print(f"\n🔔 [ BİP ] 🔴 KAYIT BAŞLADI! Mikrofona konuşun ({duration} sn)...", flush=True)
    if has_winsound:
        winsound.Beep(1000, 250)

    recording = sd.rec(int(duration * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype='float32')
    sd.wait()

    if has_winsound:
        winsound.Beep(600, 200)

    print("🟢 [ BİP ] ✅ Kayıt tamamlandı. Model tahmin ediyor...\n")

    # Ses Seviyesi Kontrolü
    max_amp = float(np.max(np.abs(recording)))
    if max_amp < 0.02:
        print(f"⚠️ UYARI: Mikrofondan çok az/hiç ses alınamadı (Genlik: %{int(max_amp*100)}). Lütfen mikrofona daha yakın ve yüksek sesle konuşun.")

    # numpy array'i torch tensor'a dönüştür: (channels, samples)
    waveform = torch.from_numpy(recording.T)
    spec = preprocess_waveform(waveform, SAMPLE_RATE).to(device)

    with torch.no_grad():
        outputs = model(spec)
        probs = F.softmax(outputs, dim=1)[0]
        confidence, predicted_idx = torch.max(probs, dim=0)

    predicted_label = idx_to_label[predicted_idx.item()]
    print("-" * 45)
    print(f"TAHMİN EDİLEN KOMUT : {predicted_label.upper()}")
    print(f"GÜVEN ORANI (Prob)  : %{confidence.item() * 100:.2f}")
    print("-" * 45)
    return predicted_label, confidence.item()




if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sesli Komut Tahmin Betiği")
    parser.add_argument("--file", type=str, help="Tahmin edilecek .wav dosyasının yolu")
    parser.add_argument("--record", action="store_true", help="Mikrofondan canlı ses kaydı alıp tahmin et")
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model, idx_to_label = load_model(checkpoint_path="model.pth", device=device)

    if args.file:
        predict_file(args.file, model, idx_to_label, device=device)
    elif args.record:
        record_and_predict(model, idx_to_label, device=device)
    else:
        # Örnek test dosyası bulmaya çalış
        sample_file = None
        for cmd in ["yes", "no", "stop", "go"]:
            path = os.path.join("./data/speech_commands", cmd)
            if os.path.exists(path):
                files = [f for f in os.listdir(path) if f.endswith(".wav")]
                if files:
                    sample_file = os.path.join(path, files[0])
                    break
        
        if sample_file:
            print("Dosya veya --record parametresi verilmedi. Örnek bir dosya ile test ediliyor...")
            predict_file(sample_file, model, idx_to_label, device=device)
        else:
            print("Kullanım Örnekleri:")
            print("  python predict.py --file ses_dosyasi.wav")
            print("  python predict.py --record")

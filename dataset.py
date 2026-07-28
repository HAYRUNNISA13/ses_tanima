"""
dataset.py - Google Speech Commands Veri Seti İndirme, İşleme ve Mel-Spektrogram Dönüşümü
"""

import os
import tarfile
import urllib.request
import torch
from torch.utils.data import Dataset, DataLoader, random_split
import torchaudio
import torchaudio.transforms as T

# Hedef sesli komut sınıfları (10 temel kelime)
COMMANDS = ["yes", "no", "up", "down", "left", "right", "on", "off", "stop", "go"]
DATA_URL = "https://storage.googleapis.com/download.tensorflow.org/data/speech_commands_v0.02.tar.gz"
SAMPLE_RATE = 16000
AUDIO_LEN = 16000  # 1 saniye (16000 örneklem)

def download_and_extract_dataset(data_dir="./data"):
    """
    Google Speech Commands v0.02 veri setini indirir ve sadece hedef komut klasörlerini çıkarır.
    Bozuk/yarım kalmış indirmeleri otomatik tespit edip yeniden indirir.
    """
    os.makedirs(data_dir, exist_ok=True)
    dataset_path = os.path.join(data_dir, "speech_commands")
    archive_path = os.path.join(data_dir, "speech_commands_v0.02.tar.gz")
    tmp_archive_path = archive_path + ".tmp"

    # Eğer tüm komut klasörleri hazırsa ve içlerinde dosya varsa indirme yapma
    all_exist = all(
        os.path.exists(os.path.join(dataset_path, cmd)) and len(os.listdir(os.path.join(dataset_path, cmd))) > 0
        for cmd in COMMANDS
    )
    if all_exist:
        print("Veri seti zaten mevcut ve hazır.")
        return dataset_path

    # Arşiv var mı ve tam/sağlam mı kontrol et
    archive_valid = False
    if os.path.exists(archive_path):
        try:
            print("Mevcut arşiv dosyası bütünlüğü kontrol ediliyor...")
            with tarfile.open(archive_path, "r:gz") as tar:
                # Arşivin son kısmını da oku ki tam indiğini doğrula
                _ = tar.getmembers()
            archive_valid = True
            print("Arşiv dosyası sağlam.")
        except Exception as e:
            print(f"Uyarı: Arşiv dosyası eksik veya bozuk saptandı ({e}). Yeniden indirilecek...")
            os.remove(archive_path)

    if not archive_valid:
        print(f"Veri seti indiriliyor: {DATA_URL} ...")
        if os.path.exists(tmp_archive_path):
            os.remove(tmp_archive_path)

        def _progress(count, block_size, total_size):
            if total_size > 0:
                percent = min(100, int(count * block_size * 100 / total_size))
                print(f"\rİndiriliyor: %{percent} ", end="", flush=True)

        try:
            urllib.request.urlretrieve(DATA_URL, tmp_archive_path, reporthook=_progress)
            os.rename(tmp_archive_path, archive_path)
            print("\nİndirme başarıyla tamamlandı.")
        except Exception as e:
            if os.path.exists(tmp_archive_path):
                os.remove(tmp_archive_path)
            raise RuntimeError(f"İndirme başarısız oldu: {e}")

    print("Veri seti ayıklanıyor (Hedef komutlar: " + ", ".join(COMMANDS) + ")...")
    os.makedirs(dataset_path, exist_ok=True)
    try:
        with tarfile.open(archive_path, "r:gz") as tar:
            for member in tar.getmembers():
                clean_name = os.path.normpath(member.name).replace('\\', '/')
                parts = [p for p in clean_name.split('/') if p not in ('.', '')]
                if parts and parts[0] in COMMANDS:
                    tar.extract(member, path=dataset_path)
        print("Ayıklama tamamlandı.")
    except Exception as e:
        print(f"HATA: Ayıklama sırasında hata oluştu: {e}")
        if os.path.exists(archive_path):
            os.remove(archive_path)
        raise RuntimeError("Bozuk arşiv silindi. Lütfen komutu tekrar çalıştırın.")

    return dataset_path



import scipy.io.wavfile as wavfile
import numpy as np

def load_audio_file(file_path):
    """
    Ses dosyasını scipy ile yükler. PyTorch 2.6+ torchaudio torchcodec bağımlılığı gerektirmez.
    """
    try:
        sr, data = wavfile.read(file_path)
        if data.dtype == np.int16:
            data = data.astype(np.float32) / 32768.0
        elif data.dtype == np.int32:
            data = data.astype(np.float32) / 2147483648.0
        elif data.dtype == np.uint8:
            data = (data.astype(np.float32) - 128.0) / 128.0
        else:
            data = data.astype(np.float32)

        tensor = torch.from_numpy(data)
        if tensor.ndim == 1:
            tensor = tensor.unsqueeze(0)
        else:
            tensor = tensor.T
        return tensor, sr
    except Exception:
        return torchaudio.load(file_path)


class SpeechCommandDataset(Dataset):
    """
    Ses dosyalarını yükleyip Mel-Spektrograma dönüştüren PyTorch Dataset sınıfı.
    """
    def __init__(self, data_path, commands=COMMANDS, sample_rate=SAMPLE_RATE, n_mels=64):
        self.data_path = data_path
        self.commands = commands
        self.label_to_idx = {cmd: i for i, cmd in enumerate(commands)}
        self.idx_to_label = {i: cmd for i, cmd in enumerate(commands)}
        self.sample_rate = sample_rate
        self.n_mels = n_mels

        self.audio_files = []
        self.labels = []

        # Dosya yollarını ve etiketleri özyinelemeli (os.walk) olarak topla
        for cmd in commands:
            cmd_dir = os.path.join(data_path, cmd)
            if os.path.isdir(cmd_dir):
                for root, _, files in os.walk(cmd_dir):
                    for f in files:
                        if f.endswith(".wav"):
                            self.audio_files.append(os.path.join(root, f))
                            self.labels.append(self.label_to_idx[cmd])

        if len(self.audio_files) == 0:
            raise RuntimeError(f"HATA: '{data_path}' dizininde seçilen komutlara ait hiç .wav dosyası bulunamadı!")

        # Mel-Spektrogram dönüşümü (torchaudio)
        self.mel_transform = T.MelSpectrogram(
            sample_rate=sample_rate,
            n_fft=1024,
            win_length=1024,
            hop_length=512,
            n_mels=n_mels
        )
        self.amp_to_db = T.AmplitudeToDB()

    def __len__(self):
        return len(self.audio_files)

def extract_peak_speech_window(waveform, target_len=AUDIO_LEN):
    """
    Ses kaydının içerisindeki en yüksek ses enerjisine sahip 1 saniyelik (16.000 örneklem)
    konuşma bölgesini otomatik tespit edip merkeze alır.
    """
    num_samples = waveform.shape[1]
    if num_samples <= target_len:
        return torch.nn.functional.pad(waveform, (0, target_len - num_samples))

    samples = waveform.squeeze(0).numpy()
    window_size = 800  # 50ms pencere
    stride = 400
    num_windows = (len(samples) - window_size) // stride + 1

    energies = np.array([
        np.sum(samples[i * stride : i * stride + window_size] ** 2)
        for i in range(num_windows)
    ])

    if len(energies) == 0 or np.max(energies) < 1e-5:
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
        segment = torch.nn.functional.pad(segment, (0, target_len - segment.shape[1]))
    return segment


class SpeechCommandDataset(Dataset):
    """
    Ses dosyalarını yükleyip Mel-Spektrograma dönüştüren PyTorch Dataset sınıfı.
    """
    def __init__(self, data_path, commands=COMMANDS, sample_rate=SAMPLE_RATE, n_mels=64):
        self.data_path = data_path
        self.commands = commands
        self.label_to_idx = {cmd: i for i, cmd in enumerate(commands)}
        self.idx_to_label = {i: cmd for i, cmd in enumerate(commands)}
        self.sample_rate = sample_rate
        self.n_mels = n_mels

        self.audio_files = []
        self.labels = []

        # Dosya yollarını ve etiketleri özyinelemeli (os.walk) olarak topla
        for cmd in commands:
            cmd_dir = os.path.join(data_path, cmd)
            if os.path.isdir(cmd_dir):
                for root, _, files in os.walk(cmd_dir):
                    for f in files:
                        if f.endswith(".wav"):
                            self.audio_files.append(os.path.join(root, f))
                            self.labels.append(self.label_to_idx[cmd])

        if len(self.audio_files) == 0:
            raise RuntimeError(f"HATA: '{data_path}' dizininde seçilen komutlara ait hiç .wav dosyası bulunamadı!")

        # Mel-Spektrogram dönüşümü (torchaudio)
        self.mel_transform = T.MelSpectrogram(
            sample_rate=sample_rate,
            n_fft=1024,
            win_length=1024,
            hop_length=512,
            n_mels=n_mels
        )
        self.amp_to_db = T.AmplitudeToDB()

    def __len__(self):
        return len(self.audio_files)

    def preprocess_audio(self, waveform, sr):
        """Ses sinyalini yeniden örnekler, VAD ile tepe konuşma alanını hizalar ve Log-Mel Spektrograma dönüştürür."""
        # Kanal sayısını 1 yap (Mono)
        if waveform.shape[0] > 1:
            waveform = torch.mean(waveform, dim=0, keepdim=True)

        # 16kHz'e resample et
        if sr != self.sample_rate:
            resampler = T.Resample(orig_freq=sr, new_freq=self.sample_rate)
            waveform = resampler(waveform)

        # VAD: Konuşmanın tepe noktasını bul ve 1 saniyeye ortala
        waveform = extract_peak_speech_window(waveform, target_len=AUDIO_LEN)

        # Mel-Spektrogram üret ve Log dB ölçeğine çevir
        mel_spec = self.mel_transform(waveform)
        log_mel_spec = self.amp_to_db(mel_spec)

        # Normalizasyon (Sıfır Ortalama, Birim Varyans)
        normalized_spec = (log_mel_spec - log_mel_spec.mean()) / (log_mel_spec.std() + 1e-6)

        return normalized_spec


    def __getitem__(self, idx):
        file_path = self.audio_files[idx]
        label = self.labels[idx]

        waveform, sr = load_audio_file(file_path)
        spec = self.preprocess_audio(waveform, sr)

        return spec, label



def get_dataloaders(data_dir="./data", batch_size=32, train_ratio=0.8, val_ratio=0.1):
    """
    Eğitim, Doğrulama ve Test DataLoader nesnelerini döndürür (İngilizce Google Speech Commands).
    """
    dataset_path = download_and_extract_dataset(data_dir)
    full_dataset = SpeechCommandDataset(dataset_path)

    total_len = len(full_dataset)
    train_len = int(total_len * train_ratio)
    val_len = int(total_len * val_ratio)
    test_len = total_len - train_len - val_len

    train_ds, val_ds, test_ds = random_split(
        full_dataset, [train_len, val_len, test_len],
        generator=torch.Generator().manual_seed(42)
    )

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False, num_workers=0)

    return train_loader, val_loader, test_loader, full_dataset.idx_to_label


def get_turkish_dataloaders(data_dir="./data/turkish_commands", batch_size=16, train_ratio=0.8, val_ratio=0.1):
    """
    Türkçe ERP Sesli Komut Veri Seti DataLoader nesnelerini döndürür.
    """
    if not os.path.exists(data_dir):
        raise RuntimeError(f"HATA: '{data_dir}' dizini bulunamadı! Lütfen önce 'python generate_turkish_dataset.py' çalıştırın.")

    turkish_commands = [d for d in os.listdir(data_dir) if os.path.isdir(os.path.join(data_dir, d))]
    full_dataset = SpeechCommandDataset(data_dir, commands=turkish_commands)

    total_len = len(full_dataset)
    train_len = int(total_len * train_ratio)
    val_len = int(total_len * val_ratio)
    test_len = total_len - train_len - val_len

    train_ds, val_ds, test_ds = random_split(
        full_dataset, [train_len, val_len, test_len],
        generator=torch.Generator().manual_seed(42)
    )

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False, num_workers=0)

    return train_loader, val_loader, test_loader, full_dataset.idx_to_label



if __name__ == "__main__":
    print("dataset.py test ediliyor...")
    train_loader, val_loader, test_loader, idx_to_label = get_dataloaders(batch_size=4)
    print(f"Sınıflar: {idx_to_label}")
    spec, label = next(iter(train_loader))
    print(f"Örnek Mel-Spektrogram Tensor Boyutu: {spec.shape}")  # Beklenen: [4, 1, 64, 32]
    print(f"Örnek Etiketler: {label}")

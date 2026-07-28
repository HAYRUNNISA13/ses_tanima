"""
model.py - Sıfırdan PyTorch Evrişimli Sinir Ağı (CNN) Mimarisi
Hazır veya önceden eğitilmiş hiçbir model (Whisper, Wav2Vec vb.) kullanılmamıştır.
"""

import torch
import torch.nn as nn
import torch.nn.functional as F

class SpeechCommandCNN(nn.Module):
    """
    Mel-Spektrogram görsellerini 10 komut sınıfına ayıran özgün 2D CNN Mimarisi.
    """
    def __init__(self, num_classes=10):
        super(SpeechCommandCNN, self).__init__()

        self.conv1 = nn.Conv2d(in_channels=1, out_channels=32, kernel_size=3, stride=1, padding=1)
        self.bn1 = nn.BatchNorm2d(32)
        self.pool1 = nn.MaxPool2d(kernel_size=2, stride=2)

        self.conv2 = nn.Conv2d(in_channels=32, out_channels=64, kernel_size=3, stride=1, padding=1)
        self.bn2 = nn.BatchNorm2d(64)
        self.pool2 = nn.MaxPool2d(kernel_size=2, stride=2)

        self.conv3 = nn.Conv2d(in_channels=64, out_channels=128, kernel_size=3, stride=1, padding=1)
        self.bn3 = nn.BatchNorm2d(128)
        self.pool3 = nn.MaxPool2d(kernel_size=2, stride=2)

        self.global_pool = nn.AdaptiveAvgPool2d((1, 1))

        self.fc1 = nn.Linear(128, 64)
        self.dropout = nn.Dropout(0.3)
        self.fc2 = nn.Linear(64, num_classes)

    def forward(self, x):
        # x boyutu: (Batch_Size, 1, Mel_Bins, Time_Steps)

        # Blok 1
        x = self.conv1(x)
        x = self.bn1(x)
        x = F.relu(x)
        x = self.pool1(x)

        # Blok 2
        x = self.conv2(x)
        x = self.bn2(x)
        x = F.relu(x)
        x = self.pool2(x)

        # Blok 3
        x = self.conv3(x)
        x = self.bn3(x)
        x = F.relu(x)
        x = self.pool3(x)

        # Global Pooling & Düzleştirme (Flatten)
        x = self.global_pool(x)
        x = x.view(x.size(0), -1)  # (Batch_Size, 128)

        # Tam Bağlantılı Katmanlar
        x = F.relu(self.fc1(x))
        x = self.dropout(x)
        logits = self.fc2(x)

        return logits


if __name__ == "__main__":
    print("model.py test ediliyor...")
    # Rastgele bir Mel-Spektrogram batch'i simüle et: (Batch=4, Channel=1, Mels=64, Frames=32)
    dummy_input = torch.randn(4, 1, 64, 32)
    model = SpeechCommandCNN(num_classes=10)
    output = model(dummy_input)

    print(f"Girdi Boyutu  : {dummy_input.shape}")
    print(f"Çıktı Boyutu  : {output.shape}")  # Beklenen: [4, 10]
    print(f"Toplam Parametre Sayısı: {sum(p.numel() for p in model.parameters() if p.requires_grad):,}")

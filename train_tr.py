"""
train_tr.py - Türkçe ERP Sesli Komut Modelinin Eğitilmesi ve Kaydedilmesi
"""

import os
import torch
import torch.nn as nn
import torch.optim as optim
import matplotlib.pyplot as plt
from dataset import get_turkish_dataloaders
from model import SpeechCommandCNN


def train_turkish_model(epochs=12, batch_size=16, lr=0.001, save_path="model_tr.pth"):
    """
    Türkçe ERP veri seti ile SpeechCommandCNN modelini eğitir.
    """
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Eğitim Cihazı: {device}")

    # Türkçe DataLoader'ları yükle
    print("Türkçe ERP Verileri yükleniyor...")
    train_loader, val_loader, test_loader, idx_to_label = get_turkish_dataloaders(batch_size=batch_size)
    print(f"Eğitilecek Türkçe Komutlar ({len(idx_to_label)} adet):")
    for idx, name in idx_to_label.items():
        print(f"  [{idx}] {name}")

    model = SpeechCommandCNN(num_classes=len(idx_to_label)).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=lr)

    train_losses, val_losses = [], []
    train_accuracies, val_accuracies = [], []
    best_val_acc = 0.0

    print("\n--- Türkçe Model Eğitimi Başlıyor ---")
    for epoch in range(1, epochs + 1):
        # 1. EĞİTİM ADIMI
        model.train()
        running_loss = 0.0
        correct = 0
        total = 0

        for specs, labels in train_loader:
            specs, labels = specs.to(device), labels.to(device)

            optimizer.zero_grad()
            outputs = model(specs)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()

            running_loss += loss.item() * specs.size(0)
            _, predicted = torch.max(outputs, 1)
            total += labels.size(0)
            correct += (predicted == labels).sum().item()

        epoch_train_loss = running_loss / total
        epoch_train_acc = (correct / total) * 100.0
        train_losses.append(epoch_train_loss)
        train_accuracies.append(epoch_train_acc)

        # 2. DOĞRULAMA ADIMI
        model.eval()
        val_running_loss = 0.0
        val_correct = 0
        val_total = 0

        with torch.no_grad():
            for specs, labels in val_loader:
                specs, labels = specs.to(device), labels.to(device)
                outputs = model(specs)
                loss = criterion(outputs, labels)

                val_running_loss += loss.item() * specs.size(0)
                _, predicted = torch.max(outputs, 1)
                val_total += labels.size(0)
                val_correct += (predicted == labels).sum().item()

        epoch_val_loss = val_running_loss / val_total
        epoch_val_acc = (val_correct / val_total) * 100.0
        val_losses.append(epoch_val_loss)
        val_accuracies.append(epoch_val_acc)

        print(f"Epoch [{epoch:02d}/{epochs:02d}] | "
              f"Train Loss: {epoch_train_loss:.4f} | Train Acc: %{epoch_train_acc:.2f} | "
              f"Val Loss: {epoch_val_loss:.4f} | Val Acc: %{epoch_val_acc:.2f}")

        # En iyi modeli kaydet
        if epoch_val_acc >= best_val_acc:
            best_val_acc = epoch_val_acc
            torch.save({
                'model_state_dict': model.state_dict(),
                'idx_to_label': idx_to_label,
            }, save_path)
            print(f" -> Türkçe Model Kaydedildi (Val Acc: %{best_val_acc:.2f}) -> {save_path}")

    print("\n--- Test Seti Değerlendirmesi ---")
    model.eval()
    test_correct = 0
    test_total = 0
    with torch.no_grad():
        for specs, labels in test_loader:
            specs, labels = specs.to(device), labels.to(device)
            outputs = model(specs)
            _, predicted = torch.max(outputs, 1)
            test_total += labels.size(0)
            test_correct += (predicted == labels).sum().item()

    print(f"Türkçe Model Test Başarımı (Accuracy): %{(test_correct / test_total) * 100.0:.2f}")

    # Grafiği kaydet
    plt.figure(figsize=(10, 4))
    plt.subplot(1, 2, 1)
    plt.plot(train_losses, label="Train Loss")
    plt.plot(val_losses, label="Val Loss")
    plt.title("Türkçe Model - Loss")
    plt.legend()

    plt.subplot(1, 2, 2)
    plt.plot(train_accuracies, label="Train Acc (%)")
    plt.plot(val_accuracies, label="Val Acc (%)")
    plt.title("Türkçe Model - Accuracy (%)")
    plt.legend()

    plt.tight_layout()
    plt.savefig("training_plot_tr.png")
    print("Grafik kaydedildi: training_plot_tr.png")

if __name__ == "__main__":
    train_turkish_model(epochs=12, batch_size=16, lr=0.001)

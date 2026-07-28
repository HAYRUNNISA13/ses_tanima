"""
train.py - Sesli Komut Tanıma Modelinin Eğitilmesi ve Kaydedilmesi
"""

import os
import torch
import torch.nn as nn
import torch.optim as optim
import matplotlib.pyplot as plt
from dataset import get_dataloaders, COMMANDS
from model import SpeechCommandCNN


def train_model(epochs=10, batch_size=64, lr=0.001, save_path="model.pth"):
    """
    Modeli eğitir, doğrulama performansını izler, en iyi ağırlıkları kaydeder ve grafik çizer.
    """
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Eğitim Cihazı: {device}")

    # DataLoader'ları yükle
    print("Veriler yükleniyor...")
    train_loader, val_loader, test_loader, idx_to_label = get_dataloaders(batch_size=batch_size)
    print(f"Toplam Komut Sayısı: {len(idx_to_label)} -> {list(idx_to_label.values())}")

    # Modeli ve optimizasyon araçlarını tanımla
    model = SpeechCommandCNN(num_classes=len(idx_to_label)).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=lr)

    train_losses, val_losses = [], []
    train_accuracies, val_accuracies = [], []
    best_val_acc = 0.0

    print("\n--- Eğitim Başlıyor ---")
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
        if epoch_val_acc > best_val_acc:
            best_val_acc = epoch_val_acc
            torch.save({
                'model_state_dict': model.state_dict(),
                'idx_to_label': idx_to_label,
                'commands': COMMANDS
            }, save_path)
            print(f" -> En iyi model kaydedildi (Val Acc: %{best_val_acc:.2f}) -> {save_path}")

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

    print(f"Test Başarımı (Accuracy): %{(test_correct / test_total) * 100.0:.2f}")

    # Grafik Çizimi
    plt.figure(figsize=(12, 4))
    
    plt.subplot(1, 2, 1)
    plt.plot(train_losses, label="Train Loss")
    plt.plot(val_losses, label="Val Loss")
    plt.xlabel("Epoch")
    plt.ylabel("Loss")
    plt.title("Eğitim ve Doğrulama Kaybı (Loss)")
    plt.legend()
    plt.grid(True)

    plt.subplot(1, 2, 2)
    plt.plot(train_accuracies, label="Train Acc (%)")
    plt.plot(val_accuracies, label="Val Acc (%)")
    plt.xlabel("Epoch")
    plt.ylabel("Başarım (%)")
    plt.title("Eğitim ve Doğrulama Başarımı (Accuracy)")
    plt.legend()
    plt.grid(True)

    plt.tight_layout()
    plt.savefig("training_plot.png")
    print("Eğitim grafiği kaydedildi: training_plot.png")


if __name__ == "__main__":
    train_model(epochs=10, batch_size=64, lr=0.001)

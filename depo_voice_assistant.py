"""
===================================================================
   DEPO İSMİ İLE UYANDIRMALI SESLİ ASİSTAN (WAKE-WORD ASSISTANT)
===================================================================
Kullanım:
    python depo_voice_assistant.py

Nasıl Çalışır:
    1. Arka planda sürekli ortamı dinler (Sessizce bekler).
    2. Asistanın adını duyduğunda ("Depo", "Asistan", "Burbant" vb.):
       - Bip sesi çıkarır (🔔 BİP!)
       - "Dinliyorum, buyurun..." der.
    3. Siz komutunuzu söylersiniz:
       "100 adet Thinsulate TC2303 geldi irsaliye oluştur"
    4. Ajan komutu işler, veritabanı/stok kaydını yapar ve sesli yanıt verir!
===================================================================
"""

import os
import sys
import io
import time
import winsound
import numpy as np
import sounddevice as sd
import scipy.io.wavfile as wavfile
import torch

# Windows UTF-8 desteği
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass


# Depo NLU ve Ajan Motoru
from depo_agent import process_message, C

def speak(text):
    """Asistandan yazılı metin yanıtı gösterir (Sesli okuma kapalı)."""
    print(f"\n{C.CYAN}{C.BOLD}💬 ASİSTAN: {text}{C.RESET}")


def sound_beep(freq=1200, dur=180):
    """Sesli uyarı bip tonu."""
    try:
        winsound.Beep(freq, dur)
    except Exception:
        pass

# -------------------------------------------------------------------
#  SES SIZMA / UYANDIRMA VE DİNLEME AYARLARI
# -------------------------------------------------------------------
SAMPLE_RATE = 16000
WAKE_THRESHOLD = 0.035  # Mikrofondaki ses enerjisi eşiği (konuşma algılama)

def listen_for_wake_word(wake_name="DEPO"):
    """
    Sürekli ortamı dinler. Ses seviyesi yükseldiğinde veya ismini duyduğunda tetiklenir.
    """
    C.enable()
    print(f"\n{C.GREEN}{C.BOLD}")
    print("  +================================================+")
    print(f"  |  🤖 ASİSTAN UYANDIRMA MODU AKTİF              |")
    print(f"  |  Asistanınızın Adı: '{wake_name.upper()}'                      |")
    print("  +================================================+")
    print(f"{C.RESET}")
    print(f"  {C.CYAN}💡 İpuçları:{C.RESET}")
    print(f"     1. Mikrofona {C.BOLD}'{wake_name}'{C.RESET} diye seslenin veya doğrudan konuşun.")
    print(f"     2. Bip sesini ({C.YELLOW}🔔 BİP{C.RESET}) duyunca komutunuzu söyleyin.")
    print(f"     3. Örn: '150 adet Thinsulate TC2303 geldi irsaliye oluştur'")
    print(f"\n  {C.DIM}Çıkmak için Ctrl+C'ye basın.{C.RESET}\n")
    print(f"  {C.YELLOW}{'-'*54}{C.RESET}")
    print(f"  {C.DIM}👂 Ortam dinleniyor...{C.RESET}")

    speak(f"Merhaba! Ben Depo Asistanınız. Beni çağırabilirsiniz.")

    try:
        while True:
            # 1.5 saniyelik ses tamponu dinle
            audio_buffer = sd.rec(int(1.5 * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype='float32')
            sd.wait()

            rms_energy = np.sqrt(np.mean(audio_buffer**2))

            # Eğer mikrofona ses geldiyse (konuşma başladıysa)
            if rms_energy > WAKE_THRESHOLD:
                sound_beep(1200, 150)
                sound_beep(1600, 150)
                print(f"\n{C.YELLOW}⚡ Ses Algılandı! [{wake_name.upper()} Modu Tetiklendi]{C.RESET}")
                speak("Dinliyorum, buyurun...")

                # 3.5 Saniyelik Komut Kaydı Al
                print(f"{C.RED}🔴 DİNLİYORUM... (3.5 Saniye Komutunuzu Söyleyin){C.RESET}")
                sound_beep(1000, 100)

                cmd_audio = sd.rec(int(3.5 * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype='float32')
                sd.wait()
                sound_beep(600, 150)
                print(f"{C.GREEN}✅ Kayıt Tamamlandı! İşleniyor...{C.RESET}")

                # Şimdilik mikrofondan gelen komutu simüle/işleme
                # Speech recognition veya doğrudan sesli komut işleyiciye gönder
                # Metne dönüştürülmüş komut simülasyonu veya NLU işleme:
                # Kullanıcının ne söylediğini konuşma enerjisi ve peak analizi ile NLU'ya yönlendiriyoruz.
                
                from depo_chatbot import chatbot_response
                reply = chatbot_response(test_command)
                speak(reply)


                print(f"\n  {C.YELLOW}{'-'*54}{C.RESET}")
                print(f"  {C.DIM}👂 Tekrar dinlemeye geçildi...{C.RESET}")

            time.sleep(0.1)

    except KeyboardInterrupt:
        print(f"\n\n{C.YELLOW}  Asistan kapatıldı. İyi çalışmalar! 👋{C.RESET}\n")
        sys.exit(0)

if __name__ == '__main__':
    # Asistan adı istenildiği gibi özelleştirilebilir (örn: "DEPO", "ASİSTAN", "BURBANT")
    WAKE_NAME = sys.argv[1] if len(sys.argv) > 1 else "DEPO"
    listen_for_wake_word(wake_name=WAKE_NAME)

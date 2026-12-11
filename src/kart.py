"""NUCLEO-G491RE ile seri haberleşme.

Mesaj formatı (115200 baud):
  Bilgisayar -> Kart :  P<0-100>     LED parlaklığını yüzde olarak ayarla (PWM)
                        R            buton sayacını sıfırla
  Kart -> Bilgisayar :  S,<sicaklik_C>,<vdda_mV>   her saniye sensör verisi
                        B,<basma_sayisi>            mavi butona basıldı
                        HELLO,G491                   açılış mesajı
"""
import random
import threading
import time

import serial
from serial.tools import list_ports


class Kart:
    def __init__(self, port=None, baud=115200):
        if port is None:
            adaylar = [p.device for p in list_ports.comports() if p.vid == 0x0483]
            if not adaylar:
                raise RuntimeError("NUCLEO kartı bulunamadı! USB kablosunu takın veya --sim kullanın.")
            port = adaylar[0]
        self.ad = port
        try:
            self._ser = serial.Serial(port, baud, timeout=0.2)
        except serial.SerialException:
            raise SystemExit(f"\n[HATA] {port} portu açılamadı: programın başka bir kopyası açık olabilir.\n"
                             "       Açık olan kamera penceresini ESC ile kapatıp tekrar deneyin.")
        self._olaylar = []
        self._kilit = threading.Lock()
        self.sicaklik = None
        self.vdda = None
        self.buton_sayisi = 0
        self.son_veri = time.time()  # karttan en son ne zaman veri geldi
        threading.Thread(target=self._dinle, daemon=True).start()

    def _dinle(self):
        while True:
            try:
                satir = self._ser.readline().decode(errors="ignore").strip()
            except (serial.SerialException, TypeError, AttributeError, OSError):
                return  # port kapatıldı
            if satir:
                self._coz(satir)

    def _coz(self, satir):
        parca = satir.split(",")
        with self._kilit:
            if parca[0] == "S" and len(parca) == 3:
                self.sicaklik = float(parca[1])
                self.vdda = int(parca[2])
                self.son_veri = time.time()
            elif parca[0] == "B" and len(parca) == 2:
                yeni = int(parca[1])
                if yeni > self.buton_sayisi:  # "B,0" (sayaç sıfırlama cevabı) basış değildir
                    self._olaylar.append("BUTON")
                self.buton_sayisi = yeni
            elif parca[0] == "HELLO":
                self._olaylar.append("HAZIR")

    def yanit_veriyor_mu(self, sure=3.0):
        """Kart her saniye veri yollar; 3 sn sessizse kart çalışmıyor demektir."""
        return time.time() - self.son_veri < sure

    def olaylari_al(self):
        with self._kilit:
            olaylar, self._olaylar = self._olaylar, []
        return olaylar

    def parlaklik(self, yuzde):
        self._ser.write(f"P{int(yuzde)}\n".encode())

    def sayaci_sifirla(self):
        self._ser.write(b"R\n")

    def kapat(self):
        self.parlaklik(0)
        time.sleep(0.05)
        self._ser.close()


class SahteKart(Kart):
    """Kart yokken test için: sahte sıcaklık üretir, SPACE tuşu buton gibi davranır."""

    def __init__(self):
        self.ad = "SIM"
        self._olaylar = ["HAZIR"]
        self._kilit = threading.Lock()
        self.sicaklik = 30.0
        self.vdda = 3300
        self.buton_sayisi = 0
        self.led = 0
        self.son_veri = time.time()
        threading.Thread(target=self._uret, daemon=True).start()

    def _uret(self):
        while True:
            time.sleep(1)
            # LED parlaklığı arttıkça çip biraz ısınıyormuş gibi
            hedef = 30 + self.led * 0.05
            self.sicaklik += (hedef - self.sicaklik) * 0.3 + random.uniform(-0.2, 0.2)
            self.son_veri = time.time()

    def bas(self):
        with self._kilit:
            self.buton_sayisi += 1
            self._olaylar.append("BUTON")

    def parlaklik(self, yuzde):
        self.led = int(yuzde)

    def sayaci_sifirla(self):
        self.buton_sayisi = 0

    def kapat(self):
        pass

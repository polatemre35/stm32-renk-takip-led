"""Laboratuvar ölçüm cihazı görünümlü ekran: ibreli kadran, osiloskop tarzı canlı grafik, nesne izi."""
import math
from collections import deque

import cv2
import numpy as np

YAZI = cv2.FONT_HERSHEY_SIMPLEX
PANEL_YUKSEKLIK = 190
EKRAN_YESIL = (120, 255, 120)    # osiloskop yeşili
ARKA = (32, 26, 18)              # koyu lacivert panel
CERCEVE = (90, 80, 60)


def yazi(img, metin, xy, boy=0.45, renk=(230, 230, 230), kalin=1):
    cv2.putText(img, metin, xy, YAZI, boy, renk, kalin, cv2.LINE_AA)


def golgeli(img, metin, xy, boy=0.6, renk=(255, 255, 255), kalin=2):
    cv2.putText(img, metin, xy, YAZI, boy, (0, 0, 0), kalin + 3, cv2.LINE_AA)
    cv2.putText(img, metin, xy, YAZI, boy, renk, kalin, cv2.LINE_AA)


def kadran(img, merkez, r, deger, baslik):
    """0-100 arası değeri gösteren yarım daire ibreli gösterge (analog ölçü aleti gibi)."""
    cx, cy = merkez
    # renkli skala: yeşil -> sarı -> kırmızı
    for i in range(0, 100, 2):
        a1, a2 = math.radians(180 + i * 1.8), math.radians(180 + (i + 2) * 1.8)
        renk = (0, int(220 - i * 1.2), int(60 + i * 1.9)) if i > 50 else (60, 200, int(40 + i * 3))
        p1 = (int(cx + r * math.cos(a1)), int(cy + r * math.sin(a1)))
        p2 = (int(cx + r * math.cos(a2)), int(cy + r * math.sin(a2)))
        cv2.line(img, p1, p2, renk, 6, cv2.LINE_AA)
    # çentikler ve sayılar
    for i in range(0, 101, 10):
        a = math.radians(180 + i * 1.8)
        ic = r - (14 if i % 50 == 0 else 9)
        cv2.line(img, (int(cx + (r - 4) * math.cos(a)), int(cy + (r - 4) * math.sin(a))),
                 (int(cx + ic * math.cos(a)), int(cy + ic * math.sin(a))), (220, 220, 220), 1, cv2.LINE_AA)
        if i % 50 == 0:
            tx, ty = int(cx + (r - 26) * math.cos(a)), int(cy + (r - 26) * math.sin(a))
            yazi(img, str(i), (tx - 8, ty + 4), 0.35, (180, 180, 180))
    # ibre
    a = math.radians(180 + max(0, min(100, deger)) * 1.8)
    uc = (int(cx + (r - 10) * math.cos(a)), int(cy + (r - 10) * math.sin(a)))
    cv2.line(img, (cx, cy), uc, (0, 0, 0), 5, cv2.LINE_AA)
    cv2.line(img, (cx, cy), uc, (60, 60, 255), 2, cv2.LINE_AA)
    cv2.circle(img, (cx, cy), 6, (200, 200, 200), -1, cv2.LINE_AA)
    (tw, _), _ = cv2.getTextSize(f"%{deger}", YAZI, 0.7, 2)
    yazi(img, f"%{deger}", (cx - tw // 2, cy + 28), 0.7, (255, 255, 255), 2)
    (tw, _), _ = cv2.getTextSize(baslik, YAZI, 0.4, 1)
    yazi(img, baslik, (cx - tw // 2, cy + 48), 0.4, (170, 170, 170))


class CanliGrafik:
    """Son N saniyenin ölçümlerini osiloskop ekranı gibi kayan çizgi olarak çizer."""

    def __init__(self, saniye=60):
        self.saniye = saniye
        self.veri = deque()  # (zaman, deger)

    def ekle(self, zaman, deger):
        if deger is None:
            return
        self.veri.append((zaman, deger))
        while self.veri and zaman - self.veri[0][0] > self.saniye:
            self.veri.popleft()

    def ciz(self, img, kutu, baslik, birim, simdi):
        x0, y0, x1, y1 = kutu
        cv2.rectangle(img, (x0, y0), (x1, y1), (20, 30, 10), -1)
        cv2.rectangle(img, (x0, y0), (x1, y1), CERCEVE, 1)
        for i in range(1, 6):  # ızgara
            gx = x0 + (x1 - x0) * i // 6
            cv2.line(img, (gx, y0), (gx, y1), (40, 60, 30), 1)
        for i in range(1, 4):
            gy = y0 + (y1 - y0) * i // 4
            cv2.line(img, (x0, gy), (x1, gy), (40, 60, 30), 1)
        yazi(img, baslik, (x0 + 6, y0 + 16), 0.42, EKRAN_YESIL)
        if len(self.veri) < 2:
            yazi(img, "veri bekleniyor...", (x0 + 6, (y0 + y1) // 2), 0.42, (90, 140, 90))
            return
        degerler = [d for _, d in self.veri]
        alt, ust = min(degerler) - 0.5, max(degerler) + 0.5
        noktalar = []
        for t, d in self.veri:
            px = int(x1 - (simdi - t) / self.saniye * (x1 - x0))
            py = int(y1 - 4 - (d - alt) / (ust - alt) * (y1 - y0 - 26))
            noktalar.append((px, py))
        cv2.polylines(img, [np.array(noktalar, np.int32)], False, (40, 120, 40), 4, cv2.LINE_AA)  # parıltı
        cv2.polylines(img, [np.array(noktalar, np.int32)], False, EKRAN_YESIL, 2, cv2.LINE_AA)
        son = degerler[-1]
        metin = f"{son:.1f} {birim}"
        (tw, _), _ = cv2.getTextSize(metin, YAZI, 0.65, 2)
        yazi(img, metin, (x1 - tw - 6, y0 + 20), 0.65, (255, 255, 255), 2)
        yazi(img, f"min {min(degerler):.1f}  max {max(degerler):.1f}  ({self.saniye} sn)", (x0 + 6, y1 - 6),
             0.35, (110, 170, 110))


class NesneIzi:
    """Nesnenin son konumlarını tutar ve arkasında incelen, solan bir kuyruk çizer."""

    def __init__(self, uzunluk=30):
        self.noktalar = deque(maxlen=uzunluk)

    def ekle(self, nokta):
        self.noktalar.append(nokta)

    def temizle(self):
        if self.noktalar:
            self.noktalar.popleft()

    def ciz(self, img, renk):
        n = len(self.noktalar)
        for i in range(1, n):
            kalinlik = max(1, int(10 * i / n))
            cv2.line(img, self.noktalar[i - 1], self.noktalar[i], renk, kalinlik, cv2.LINE_AA)


def alt_panel(genislik, d, grafik, maske, simdi):
    """Kameranın altındaki ölçüm cihazı paneli."""
    panel = np.full((PANEL_YUKSEKLIK, genislik, 3), ARKA, dtype=np.uint8)
    cv2.line(panel, (0, 0), (genislik, 0), CERCEVE, 2)

    kadran(panel, (95, 112), 78, d["parlaklik"], "LED PARLAKLIK (PWM)")

    grafik.ciz(panel, (195, 12, 480, PANEL_YUKSEKLIK - 12), "STM32 IC SICAKLIK", "C", simdi)

    # sağ: maske önizleme + bilgiler
    mk = cv2.cvtColor(cv2.resize(maske, (140, 105)), cv2.COLOR_GRAY2BGR)
    mk[mk[..., 0] > 0] = d["renk_bgr"]
    panel[12:117, genislik - 152:genislik - 12] = mk
    cv2.rectangle(panel, (genislik - 152, 12), (genislik - 12, 117), CERCEVE, 1)
    yazi(panel, "MASKE", (genislik - 148, 26), 0.35, (200, 200, 200))
    y = 136
    for etiket, deger in [("Takip", d["mod"]), ("VDDA", d["vdda"]), ("Kayit", str(d["kayit"]))]:
        yazi(panel, etiket, (genislik - 152, y), 0.38, (150, 150, 150))
        yazi(panel, deger, (genislik - 100, y), 0.42, (240, 240, 240))
        y += 18
    return panel

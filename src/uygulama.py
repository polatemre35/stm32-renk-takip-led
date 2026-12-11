"""Renkli Nesne Takibi ile LED Parlaklık Kontrolü

Kameraya renkli bir nesne (kırmızı / yeşil / mavi kapak, kalem vb.) gösterilir.
  * Nesnenin ekrandaki YATAY konumu -> NUCLEO kartındaki LED'in parlaklığı (PWM, %0-100)
  * Kart her saniye kendi iç sıcaklık sensörünü ve besleme voltajını gönderir
  * Karttaki mavi USER butonuna basınca o anki görüntü + veriler TinyDB'ye "kayıt" olarak yazılır
  * Ayrıca 2 saniyede bir ölçümler TinyDB'ye otomatik yazılır

Çalıştırma:
  python src/uygulama.py           -> kart bağlıyken
  python src/uygulama.py --sim     -> kart yokken (SPACE = buton)

Tuşlar: 1 kırmızı, 2 yeşil, 3 mavi, 4 beyaz, 5 siyah takip et,  6 = EL MODU
        Fareyle nesneye TIKLA = o nesnenin rengini takip et
Çıkışta bu oturumun "Deney Raporu" (HTML) tarayıcıda açılır.
        SPACE = buton (sim),  ESC = çıkış
"""
import argparse
import os
import time

import cv2
import numpy as np

import rapor_html
from depo import VERI_KLASORU, Depo
from el import el_bul, el_ciz
from gosterge import CanliGrafik, NesneIzi, alt_panel, golgeli
from kart import Kart, SahteKart

PENCERE = "Renk Takip - LED Kontrol"

# HSV renk aralıkları (OpenCV'de H: 0-179, S ve V: 0-255)
# Kırmızı, renk çemberinin iki ucunda (0 ve 179 civarı) olduğu için iki aralık kullanılır.
RENKLER = {
    # Cilt rengi de kırmızımsıdır ama doygunluğu düşüktür (S ~ 80-120); S >= 130 cildi dışarıda bırakır
    "kirmizi": [((0, 130, 50), (10, 255, 255)), ((165, 130, 50), (179, 255, 255))],
    "yesil": [((35, 60, 40), (85, 255, 255))],
    "mavi": [((90, 80, 40), (130, 255, 255))],
    "beyaz": [((0, 0, 190), (179, 45, 255))],   # doygunluğu düşük, çok parlak
    "siyah": [((0, 0, 0), (179, 255, 55))],     # parlaklığı çok düşük
}
CIZIM_RENGI = {
    "kirmizi": (0, 0, 255), "yesil": (0, 200, 0), "mavi": (255, 80, 0),
    "beyaz": (255, 255, 255), "siyah": (60, 60, 60), "secilen": (255, 0, 255),
}
TUSLAR = {ord("1"): "kirmizi", ord("2"): "yesil", ord("3"): "mavi", ord("4"): "beyaz", ord("5"): "siyah"}
CEKIRDEK = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))


def renk_ornekle(kare, x, y):
    """Fareyle tıklanan noktanın rengine göre HSV aralığı oluşturur (her rengi takip edebilmek için)."""
    hsv = cv2.cvtColor(cv2.GaussianBlur(kare, (11, 11), 0), cv2.COLOR_BGR2HSV)
    h0, w0 = hsv.shape[:2]
    bolge = hsv[max(0, y - 5):min(h0, y + 6), max(0, x - 5):min(w0, x + 6)].reshape(-1, 3)
    h, s, v = (int(n) for n in np.median(bolge, axis=0))
    if s < 50:  # renksiz (beyaz/gri/siyah tonları): parlaklığa göre ayır
        return [((0, 0, max(0, v - 45)), (179, 60, min(255, v + 45)))]
    alt_s, alt_v = max(50, s - 70), max(40, v - 80)
    if h - 10 < 0:
        return [((0, alt_s, alt_v), (h + 10, 255, 255)), ((180 + h - 10, alt_s, alt_v), (179, 255, 255))]
    if h + 10 > 179:
        return [((h - 10, alt_s, alt_v), (179, 255, 255)), ((0, alt_s, alt_v), (h + 10 - 180, 255, 255))]
    return [((h - 10, alt_s, alt_v), (h + 10, 255, 255))]


def nesne_bul(kare, renk):
    """Seçili renkteki en büyük nesnenin merkezini ve alanını döndürür."""
    hsv = cv2.cvtColor(cv2.GaussianBlur(kare, (11, 11), 0), cv2.COLOR_BGR2HSV)
    maske = np.zeros(hsv.shape[:2], dtype=np.uint8)
    for alt, ust in RENKLER[renk]:
        maske |= cv2.inRange(hsv, np.array(alt), np.array(ust))
    maske = cv2.morphologyEx(maske, cv2.MORPH_OPEN, CEKIRDEK)    # küçük gürültüleri sil
    maske = cv2.morphologyEx(maske, cv2.MORPH_CLOSE, CEKIRDEK)   # nesnedeki delikleri kapat

    yukseklik, genislik = maske.shape
    en_fazla = 0.6 * yukseklik * genislik
    en_iyi, en_iyi_alan = None, 0
    konturlar, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for k in konturlar:
        alan = cv2.contourArea(k)
        if alan < 1500 or alan > en_fazla:      # çok küçük = gürültü, çok büyük = arka plan
            continue
        if renk in ("beyaz", "siyah", "secilen"):
            x, y, w, h = cv2.boundingRect(k)
            # Beyaz duvar / karanlık köşe gibi kenarlara yapışık büyük bölgeler arka plandır
            if (x <= 2 or y <= 2 or x + w >= genislik - 2 or y + h >= yukseklik - 2) and alan > 0.15 * yukseklik * genislik:
                continue
        if alan > en_iyi_alan:
            en_iyi, en_iyi_alan = k, alan
    if en_iyi is None:
        return None, maske
    (x, y), yaricap = cv2.minEnclosingCircle(en_iyi)
    return (int(x), int(y), int(yaricap), int(en_iyi_alan)), maske


def calistir():
    p = argparse.ArgumentParser()
    p.add_argument("--sim", action="store_true", help="kart olmadan çalış")
    p.add_argument("--port", default=None)
    p.add_argument("--kamera", type=int, default=0)
    p.add_argument("--rapor-yok", action="store_true", help="çıkışta HTML raporu açma")
    a = p.parse_args()

    kart = SahteKart() if a.sim else Kart(a.port)
    depo = Depo()
    oturum = time.strftime("%Y-%m-%d %H:%M:%S")  # bu çalıştırmanın kimliği (rapor için)
    resim_klasoru = os.path.join(VERI_KLASORU, "resimler")
    os.makedirs(resim_klasoru, exist_ok=True)

    cap = cv2.VideoCapture(a.kamera, cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY)
    if not cap.isOpened():
        raise SystemExit("Kamera açılamadı (--kamera 1 deneyin)")

    renk = "kirmizi"   # "el" = el modu
    tiklama = {}       # fareyle tıklanan nokta (renk seçmek için)

    def fare(olay, x, y, bayrak, param):
        if olay == cv2.EVENT_LBUTTONDOWN:
            tiklama["xy"] = (x, y)

    cv2.namedWindow(PENCERE)
    cv2.setMouseCallback(PENCERE, fare)
    grafik = CanliGrafik(60)
    iz = NesneIzi(30)
    parlaklik, gonderilen, son_olcum, son_grafik = 0, -1, 0.0, 0.0
    print(f"Kart: {kart.ad} | Veri tabanı: TinyDB ({VERI_KLASORU}) | Oturum: {oturum}")

    while True:
        ok, kare = cap.read()
        if not ok:
            break
        kare = cv2.flip(kare, 1)  # ayna görüntüsü: sağa giderken nesne de sağa gitsin
        h, w = kare.shape[:2]
        simdi = time.time()

        if "xy" in tiklama:  # tıklanan noktanın rengini öğren ve onu takip et
            tx, ty = tiklama.pop("xy")
            if ty < h:  # alt panele tıklanırsa yok say
                RENKLER["secilen"] = renk_ornekle(kare, tx, ty)
                CIZIM_RENGI["secilen"] = tuple(int(c) for c in kare[ty, tx])
                renk = "secilen"
                print(f"Tıklanan renk seçildi: HSV aralığı {RENKLER['secilen']}")

        # --- Nesneyi / eli bul, parlaklığı hesapla ---
        temiz = kare.copy()  # buton kaydı için üzerine çizim yapılmamış görüntü
        if renk == "el":
            sonuc, maske = el_bul(kare)
            nesne = sonuc[:4] if sonuc else None
            el_ciz(kare, sonuc)
            hedef = 0 if (sonuc and sonuc[4] == 0) else (int(np.clip(sonuc[0] / w * 100, 0, 100)) if sonuc else None)
            cizim_renk = (0, 220, 255)
        else:
            nesne, maske = nesne_bul(kare, renk)
            hedef = int(np.clip(nesne[0] / w * 100, 0, 100)) if nesne else None
            cizim_renk = CIZIM_RENGI[renk]
        if nesne:
            x, y, r, alan = nesne
            iz.ekle((x, y))
            iz.ciz(kare, cizim_renk)
            if renk != "el":
                cv2.circle(kare, (x, y), r, (0, 0, 0), 6)
                cv2.circle(kare, (x, y), r, cizim_renk, 3)
                cv2.circle(kare, (x, y), 4, (255, 255, 255), -1)
        else:
            iz.temizle()
            iz.ciz(kare, cizim_renk)
        if hedef is not None:
            parlaklik = int(parlaklik * 0.6 + hedef * 0.4)  # yumuşatma
        else:
            parlaklik = int(parlaklik * 0.9)  # nesne yoksa LED yavaşça söner

        if abs(parlaklik - gonderilen) >= 2 or (parlaklik == 0 and gonderilen != 0):
            kart.parlaklik(parlaklik)
            gonderilen = parlaklik

        # --- Karttan gelen olaylar ---
        for olay in kart.olaylari_al():
            if olay == "HAZIR":
                print("Kart hazır.")
            elif olay == "BUTON":
                dosya = time.strftime("kayit_%Y%m%d_%H%M%S.jpg")
                cv2.imwrite(os.path.join(resim_klasoru, dosya), temiz)
                depo.kayit_ekle(renk=renk, parlaklik=parlaklik, sicaklik=kart.sicaklik, oturum=oturum,
                                buton_no=kart.buton_sayisi, nesne_var=nesne is not None, resim=dosya)
                print(f"Buton #{kart.buton_sayisi}: kayıt alındı -> {dosya}")

        # --- Periyodik ölçüm kaydı (veritabanı) ve canlı grafik ---
        if simdi - son_olcum >= 2:
            son_olcum = simdi
            depo.olcum_ekle(renk=renk, x=nesne[0] if nesne else None, alan=nesne[3] if nesne else 0,
                            parlaklik=parlaklik, sicaklik=kart.sicaklik, vdda=kart.vdda, oturum=oturum)
        if simdi - son_grafik >= 1:
            son_grafik = simdi
            grafik.ekle(simdi, kart.sicaklik)

        # --- Ekran: kamera + alt ölçüm paneli ---
        mod_adi = "EL MODU" if renk == "el" else renk.upper()
        golgeli(kare, f"Takip: {mod_adi}", (12, 32), 0.8, cizim_renk, 2)
        golgeli(kare, f"Buton: {kart.buton_sayisi}", (12, 60), 0.55, (255, 255, 255), 1)
        golgeli(kare, "1-5 renk  6 el modu  Tikla: renk sec  ESC: cikis", (12, h - 12), 0.45, (255, 255, 255), 1)
        if not kart.yanit_veriyor_mu():
            # Kart yazılımı çalışmıyor (ör. yükleme yarıda kesildi): kullanıcıyı uyar
            cv2.rectangle(kare, (0, h // 2 - 45), (w, h // 2 + 30), (0, 0, 180), -1)
            golgeli(kare, "KART YANIT VERMIYOR!", (20, h // 2 - 12), 0.9, (255, 255, 255), 2)
            golgeli(kare, "ESC ile cik, calistir.bat'i tekrar calistir (kart yeniden programlanir)",
                    (20, h // 2 + 15), 0.45, (255, 255, 255), 1)
        bilgi = {"parlaklik": parlaklik, "mod": mod_adi, "renk_bgr": cizim_renk, "kayit": len(depo.kayitlar),
                 "vdda": f"{kart.vdda} mV" if kart.vdda else "--"}
        ekran = np.vstack([kare, alt_panel(w, bilgi, grafik, maske, simdi)])
        cv2.imshow(PENCERE, ekran)

        tus = cv2.waitKey(1) & 0xFF
        if tus == 27:
            break
        elif tus in TUSLAR:
            renk = TUSLAR[tus]
        elif tus in (ord("6"), ord("e")):
            renk = "el"
        elif tus == ord(" ") and isinstance(kart, SahteKart):
            kart.bas()

    cap.release()
    cv2.destroyAllWindows()
    kart.kapat()
    if not a.rapor_yok:
        print("Deney raporu hazırlanıyor...")
        print("Rapor:", rapor_html.olustur(oturum))


if __name__ == "__main__":
    calistir()

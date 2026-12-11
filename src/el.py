"""El modu: kameraya gösterilen eli cilt rengiyle bulur ve parmakları sayar.

Yöntem:
  1. Görüntü YCrCb renk uzayına çevrilir. Cilt rengi, ten tonundan bağımsız olarak
     Cr ve Cb kanallarında dar bir aralıkta toplanır (parlaklık Y kanalında ayrı durur).
  2. Yüz de cilt rengi olduğu için sadece ekranın ALT kısmı ("el bölgesi") incelenir.
  3. En büyük cilt bölgesi el kabul edilir; dışbükey örtü (convex hull) ve dışbükeylik
     kusurları (convexity defects) ile parmak araları bulunur -> parmak sayısı.
"""
import math

import cv2
import numpy as np

BOLGE_BASLANGIC = 0.45  # ekranın üstten %45'inden aşağısı el bölgesi
CEKIRDEK = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))


def el_bul(kare):
    """(sonuc, maske) döndürür. sonuc: None ya da (x, y, yaricap, alan, parmak, kontur)."""
    h, w = kare.shape[:2]
    y0 = int(h * BOLGE_BASLANGIC)
    ycrcb = cv2.cvtColor(cv2.GaussianBlur(kare, (7, 7), 0), cv2.COLOR_BGR2YCrCb)
    maske = cv2.inRange(ycrcb, np.array((40, 135, 85)), np.array((255, 180, 135)))
    maske[:y0] = 0  # el bölgesi dışını yok say (yüz genelde üstte)
    maske = cv2.morphologyEx(maske, cv2.MORPH_OPEN, CEKIRDEK)
    maske = cv2.morphologyEx(maske, cv2.MORPH_CLOSE, CEKIRDEK, iterations=2)

    konturlar, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not konturlar:
        return None, maske
    el = max(konturlar, key=cv2.contourArea)
    alan = cv2.contourArea(el)
    if alan < 4000 or alan > 0.5 * w * (h - y0):
        return None, maske

    m = cv2.moments(el)
    cx, cy = int(m["m10"] / m["m00"]), int(m["m01"] / m["m00"])
    (_, _), yaricap = cv2.minEnclosingCircle(el)
    return (cx, cy, int(yaricap), int(alan), parmak_say(el), el), maske


def parmak_say(kontur):
    """Parmak araları (derin ve dar açılı girintiler) sayılır; parmak = ara + 1."""
    hull = cv2.convexHull(kontur, returnPoints=False)
    if hull is None or len(hull) < 4:
        return 0
    try:
        kusurlar = cv2.convexityDefects(kontur, hull)
    except cv2.error:
        return 0
    if kusurlar is None:
        return 0
    aralar = 0
    for bas, son, uzak, derinlik in kusurlar.reshape(-1, 4):  # OpenCV 4 ve 5 uyumlu
        a, b, c = kontur[bas][0], kontur[son][0], kontur[uzak][0]
        ab, ac, bc = np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(b - c)
        if ac * bc == 0:
            continue
        aci = math.degrees(math.acos(max(-1.0, min(1.0, (ac ** 2 + bc ** 2 - ab ** 2) / (2 * ac * bc)))))
        if aci < 90 and derinlik / 256.0 > 18:  # dar ve derin girinti = iki parmak arası
            aralar += 1
    if aralar:
        return min(5, aralar + 1)
    # Girinti yoksa: ya yumruk ya tek parmak. Merkezden çok yukarı uzanan çıkıntı = 1 parmak
    m = cv2.moments(kontur)
    cy = m["m01"] / m["m00"]
    en_ust = kontur[:, 0, 1].min()
    avuc = math.sqrt(cv2.contourArea(kontur) / math.pi)  # avuç yarıçapı tahmini
    return 1 if (cy - en_ust) > 1.6 * avuc else 0


def el_ciz(kare, sonuc):
    """El bölgesini, eli ve parmak sayısını çizer."""
    h, w = kare.shape[:2]
    y0 = int(h * BOLGE_BASLANGIC)
    for x in range(0, w, 16):  # kesikli çizgi: el bölgesinin sınırı
        cv2.line(kare, (x, y0), (x + 8, y0), (0, 220, 255), 1)
    cv2.putText(kare, "EL BOLGESI", (w - 120, y0 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 220, 255), 1, cv2.LINE_AA)
    if sonuc is None:
        return
    cx, cy, r, alan, parmak, kontur = sonuc
    cv2.drawContours(kare, [cv2.convexHull(kontur)], -1, (0, 220, 255), 2)
    cv2.drawContours(kare, [kontur], -1, (0, 140, 255), 1)
    cv2.circle(kare, (cx, cy), 6, (255, 255, 255), -1)
    metin = "YUMRUK - LED KAPALI" if parmak == 0 else f"{parmak} PARMAK"
    cv2.putText(kare, metin, (cx - 60, max(20, cy - r - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 5, cv2.LINE_AA)
    cv2.putText(kare, metin, (cx - 60, max(20, cy - r - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 255), 2, cv2.LINE_AA)

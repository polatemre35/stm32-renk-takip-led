"""TinyDB'deki ölçümleri okuyup grafik + istatistik çıkarır.

  python src/grafik.py            -> data/grafik.png oluşturur ve ekranda gösterir
"""
import os
from collections import Counter
from datetime import datetime

import matplotlib.pyplot as plt

from depo import VERI_KLASORU, Depo


def main():
    depo = Depo()
    olcumler = [o for o in depo.tumu("olcumler") if o.get("sicaklik") is not None]
    kayitlar = depo.tumu("kayitlar")

    if not olcumler:
        print("Henüz ölçüm yok. Önce src/uygulama.py çalıştırın.")
        return

    sicakliklar = [o["sicaklik"] for o in olcumler]
    print(f"Ölçüm sayısı      : {len(olcumler)}")
    print(f"Sıcaklık ort/min/max: {sum(sicakliklar)/len(sicakliklar):.1f} / {min(sicakliklar):.1f} / {max(sicakliklar):.1f} °C")
    print(f"Buton kayıtları   : {len(kayitlar)}")
    for renk, sayi in Counter(k["renk"] for k in kayitlar).items():
        print(f"   {renk:<8}: {sayi}")
    print(f"35°C üstü ölçüm   : {len(depo.sicak_olcumler(35))}")

    zaman = [datetime.strptime(o["t"], "%Y-%m-%d %H:%M:%S") for o in olcumler]
    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(9, 6))
    ax1.plot(zaman, sicakliklar, color="tab:red")
    ax1.set_ylabel("STM32 sıcaklık (°C)")
    ax1.grid(alpha=0.3)
    ax2.plot(zaman, [o["parlaklik"] for o in olcumler], color="tab:orange")
    ax2.set_ylabel("LED parlaklık (%)")
    ax2.set_xlabel("Zaman")
    ax2.grid(alpha=0.3)
    fig.suptitle("Renk Takip Projesi - Kayıtlı Ölçümler (TinyDB)")
    fig.autofmt_xdate()
    cikti = os.path.join(VERI_KLASORU, "grafik.png")
    fig.savefig(cikti, dpi=120)
    print(f"Grafik kaydedildi: {os.path.abspath(cikti)}")
    plt.show()


if __name__ == "__main__":
    main()

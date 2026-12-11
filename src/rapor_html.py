"""Oturum sonu "Deney Raporu": TinyDB'deki bu oturuma ait ölçüm ve kayıtlardan HTML rapor üretir.

Program kapanınca otomatik oluşturulur ve tarayıcıda açılır (data/rapor.html).
Elle çalıştırmak için:  python src/rapor_html.py           (en son oturum)
                         python src/rapor_html.py --hepsi   (tüm kayıtlar)
"""
import argparse
import base64
import html
import io
import os
import webbrowser
from collections import Counter
from datetime import datetime

import matplotlib

matplotlib.use("Agg")  # pencere açmadan resim üret
import matplotlib.pyplot as plt  # noqa: E402

from depo import VERI_KLASORU, Depo  # noqa: E402

RENK_ADI = {"kirmizi": "Kırmızı", "yesil": "Yeşil", "mavi": "Mavi", "beyaz": "Beyaz", "siyah": "Siyah",
            "secilen": "Tıklanan renk", "el": "El modu"}
RENK_KODU = {"kirmizi": "#e5484d", "yesil": "#46a758", "mavi": "#3e7bfa", "beyaz": "#d0d4da", "siyah": "#555",
             "secilen": "#c45cf0", "el": "#f5a524"}


def _png(fig):
    tampon = io.BytesIO()
    fig.savefig(tampon, format="png", dpi=110, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(tampon.getvalue()).decode()


def _zaman(t):
    return datetime.strptime(t, "%Y-%m-%d %H:%M:%S")


def grafik_olcum(olcumler):
    olcumler = [o for o in olcumler if o.get("sicaklik") is not None]
    if len(olcumler) < 2:
        return None
    zaman = [_zaman(o["t"]) for o in olcumler]
    plt.rcParams.update({"font.size": 9})
    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(8.5, 4.6), facecolor="white")
    ax1.plot(zaman, [o["sicaklik"] for o in olcumler], color="#e5484d", lw=1.8)
    ax1.set_ylabel("Sıcaklık (°C)")
    ax2.fill_between(zaman, [o["parlaklik"] for o in olcumler], color="#f5a524", alpha=0.35, lw=0)
    ax2.plot(zaman, [o["parlaklik"] for o in olcumler], color="#d4880f", lw=1.4)
    ax2.set_ylabel("LED (%)")
    ax2.set_ylim(0, 100)
    for ax in (ax1, ax2):
        ax.grid(alpha=0.25)
        ax.spines[["top", "right"]].set_visible(False)
    fig.autofmt_xdate()
    return _png(fig)


def grafik_renkler(sayac):
    if not sayac:
        return None
    adlar = list(sayac)
    fig, ax = plt.subplots(figsize=(4.2, 2.6), facecolor="white")
    ax.barh([RENK_ADI.get(a, a) for a in adlar], [sayac[a] for a in adlar],
            color=[RENK_KODU.get(a, "#888") for a in adlar], edgecolor="#333", linewidth=0.4)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlabel("Ölçüm sayısı (2 sn'de bir)")
    ax.invert_yaxis()
    return _png(fig)


def olustur(oturum=None, ac=True):
    depo = Depo()
    olcumler, kayitlar = depo.tumu("olcumler"), depo.tumu("kayitlar")
    if oturum is None:  # en son oturum
        oturumlar = sorted({o.get("oturum") for o in olcumler if o.get("oturum")})
        oturum = oturumlar[-1] if oturumlar else None
    if oturum != "hepsi" and oturum is not None:
        olcumler = [o for o in olcumler if o.get("oturum") == oturum]
        kayitlar = [k for k in kayitlar if k.get("oturum") == oturum]

    sicaklar = [o["sicaklik"] for o in olcumler if o.get("sicaklik") is not None]
    parlak = [o["parlaklik"] for o in olcumler]
    mod_sayac = Counter(o.get("renk", "?") for o in olcumler)
    nesneli = sum(1 for o in olcumler if o.get("x") is not None)
    sure = "-"
    if len(olcumler) >= 2:
        sn = int((_zaman(olcumler[-1]["t"]) - _zaman(olcumler[0]["t"])).total_seconds())
        sure = f"{sn // 60} dk {sn % 60} sn"

    kartlar = [
        ("Oturum süresi", sure),
        ("Ölçüm sayısı", str(len(olcumler))),
        ("Ort. sıcaklık", f"{sum(sicaklar) / len(sicaklar):.1f} °C" if sicaklar else "-"),
        ("Min / Max", f"{min(sicaklar):.1f} / {max(sicaklar):.1f} °C" if sicaklar else "-"),
        ("Ort. LED", f"%{sum(parlak) / len(parlak):.0f}" if parlak else "-"),
        ("Nesne görülme", f"%{100 * nesneli / len(olcumler):.0f}" if olcumler else "-"),
        ("Buton kaydı", str(len(kayitlar))),
        ("En çok mod", RENK_ADI.get(mod_sayac.most_common(1)[0][0], "-") if mod_sayac else "-"),
    ]
    g1, g2 = grafik_olcum(olcumler), grafik_renkler(mod_sayac)

    satirlar = []
    for k in reversed(kayitlar):
        foto = f'<img src="resimler/{html.escape(k["resim"])}" alt="">' if k.get("resim") else ""
        sic = f'{k["sicaklik"]:.1f} °C' if k.get("sicaklik") is not None else "-"
        satirlar.append(
            f'<tr><td>{foto}</td><td>{html.escape(k["t"])}</td>'
            f'<td><span class="nokta" style="background:{RENK_KODU.get(k.get("renk"), "#888")}"></span>'
            f'{RENK_ADI.get(k.get("renk"), k.get("renk", "-"))}</td>'
            f'<td>%{k.get("parlaklik", 0)}</td><td>{sic}</td><td>#{k.get("buton_no", "-")}</td></tr>')

    baslik_zaman = oturum if oturum and oturum != "hepsi" else "Tüm kayıtlar"
    sayfa = f"""<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><title>Deney Raporu - Renk Takip ve LED Kontrol</title>
<style>
 body {{ margin:0; font:15px/1.5 "Segoe UI",system-ui,sans-serif; background:#f4f1ea; color:#23201b; }}
 .sayfa {{ max-width:960px; margin:0 auto; padding:40px 32px 60px; }}
 header {{ border-bottom:3px double #23201b; padding-bottom:14px; margin-bottom:26px; }}
 .ust {{ font-size:12px; letter-spacing:2px; text-transform:uppercase; color:#7a7367; }}
 h1 {{ font-family:Georgia,serif; font-size:32px; margin:4px 0 6px; }}
 .alt {{ color:#5d574d; }}
 h2 {{ font-family:Georgia,serif; font-size:20px; margin:34px 0 12px; border-left:4px solid #d4880f; padding-left:10px; }}
 .kartlar {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; }}
 .kart {{ background:#fffdf8; border:1px solid #e2dccf; border-radius:8px; padding:12px 14px; }}
 .kart .e {{ font-size:12px; color:#7a7367; }} .kart .d {{ font-size:20px; font-weight:700; margin-top:2px; }}
 .grafik {{ background:#fff; border:1px solid #e2dccf; border-radius:8px; padding:10px; text-align:center; }}
 .grafik img {{ max-width:100%; }}
 .iki {{ display:grid; grid-template-columns:1fr 1.2fr; gap:16px; align-items:start; }}
 table {{ width:100%; border-collapse:collapse; background:#fffdf8; border:1px solid #e2dccf; border-radius:8px; overflow:hidden; }}
 th,td {{ padding:8px 10px; border-bottom:1px solid #ece6da; text-align:left; font-size:14px; }}
 th {{ background:#ebe5d8; font-size:12px; text-transform:uppercase; letter-spacing:1px; color:#5d574d; }}
 td img {{ width:110px; border-radius:4px; display:block; }}
 .nokta {{ display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:6px; border:1px solid #0003; }}
 .yontem li {{ margin:4px 0; }} .bos {{ color:#7a7367; font-style:italic; }}
 footer {{ margin-top:40px; font-size:12px; color:#7a7367; border-top:1px solid #d8d1c3; padding-top:10px; }}
 @media print {{ body {{ background:#fff; }} }}
</style></head><body><div class="sayfa">
<header>
 <div class="ust">Deney Raporu · NUCLEO-G491RE · OpenCV · TinyDB</div>
 <h1>Renk Takip ile LED Parlaklık Kontrolü</h1>
 <div class="alt">Oturum: <b>{html.escape(str(baslik_zaman))}</b> · Rapor oluşturma: {datetime.now():%d.%m.%Y %H:%M}</div>
</header>

<h2>Özet</h2>
<div class="kartlar">{"".join(f'<div class="kart"><div class="e">{e}</div><div class="d">{d}</div></div>' for e, d in kartlar)}</div>

<h2>Sıcaklık ve LED parlaklığı</h2>
<div class="grafik">{f'<img src="{g1}" alt="grafik">' if g1 else '<p class="bos">Grafik için yeterli ölçüm yok.</p>'}</div>

<div class="iki">
 <div><h2>Takip modları</h2>
  <div class="grafik">{f'<img src="{g2}" alt="modlar">' if g2 else '<p class="bos">Veri yok.</p>'}</div></div>
 <div><h2>Yöntem</h2><ul class="yontem">
  <li><b>Görüntü işleme:</b> HSV renk maskesi (renk modları), YCrCb cilt maskesi + dışbükey örtü ile parmak sayma (el modu).</li>
  <li><b>STM32 → PC:</b> ADC1 ile çipin dahili sıcaklık sensörü ve VREFINT, saniyede bir seri port üzerinden.</li>
  <li><b>PC → STM32:</b> nesne konumu %0-100 parlaklığa çevrilip TIM2 PWM ile LD2 LED'ine uygulanır.</li>
  <li><b>NoSQL:</b> ölçümler 2 sn'de bir, buton kayıtları basıldıkça TinyDB'ye JSON doküman olarak yazılır.</li>
 </ul></div>
</div>

<h2>Buton ile alınan kayıtlar</h2>
{f'<table><tr><th>Görüntü</th><th>Zaman</th><th>Mod</th><th>LED</th><th>Sıcaklık</th><th>Buton</th></tr>{"".join(satirlar)}</table>' if satirlar else '<p class="bos">Bu oturumda karttaki mavi butona basılmadı.</p>'}

<footer>Bu rapor src/rapor_html.py tarafından TinyDB veritabanındaki (data/olcumler.json) verilerden otomatik üretilmiştir.</footer>
</div></body></html>"""

    yol = os.path.join(VERI_KLASORU, "rapor.html")
    with open(yol, "w", encoding="utf-8") as f:
        f.write(sayfa)
    if ac:
        webbrowser.open("file:///" + os.path.abspath(yol).replace("\\", "/"))
    return yol


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--hepsi", action="store_true", help="tüm oturumların verisiyle rapor")
    a = ap.parse_args()
    print("Rapor:", olustur("hepsi" if a.hepsi else None))

"""TinyDB tabanlı NoSQL depolama.

TinyDB, verileri JSON dokümanları olarak saklayan, sunucu gerektirmeyen bir NoSQL
(doküman tabanlı) veri tabanıdır. Tüm veriler data/olcumler.json dosyasındadır.

Tablolar:
  olcumler   -> {t, renk, x, alan, parlaklik, sicaklik, vdda}   (2 saniyede bir)
  kayitlar   -> {t, renk, parlaklik, sicaklik, buton_no, resim}  (karttaki butona basınca)
"""
import os
import time

from tinydb import Query, TinyDB

VERI_KLASORU = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")


class Depo:
    def __init__(self, dosya="olcumler.json"):
        os.makedirs(VERI_KLASORU, exist_ok=True)
        self.db = TinyDB(os.path.join(VERI_KLASORU, dosya), indent=1, ensure_ascii=False)
        self.olcumler = self.db.table("olcumler")
        self.kayitlar = self.db.table("kayitlar")

    def olcum_ekle(self, **veri):
        veri["t"] = time.strftime("%Y-%m-%d %H:%M:%S")
        return self.olcumler.insert(veri)

    def kayit_ekle(self, **veri):
        veri["t"] = time.strftime("%Y-%m-%d %H:%M:%S")
        return self.kayitlar.insert(veri)

    def renge_gore(self, renk):
        q = Query()
        return self.kayitlar.search(q.renk == renk)

    def sicak_olcumler(self, esik):
        q = Query()
        return self.olcumler.search((q.sicaklik != None) & (q.sicaklik > esik))  # noqa: E711

    def tumu(self, tablo="olcumler"):
        return self.db.table(tablo).all()

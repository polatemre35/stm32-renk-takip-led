# Renkli Nesne Takibi ile LED Parlaklık Kontrolü ve Sıcaklık İzleme

Kameraya gösterilen **renkli bir nesnenin** ya da **elin** konumu bulunur; nesne sola-sağa hareket ettikçe
**NUCLEO-G491RE** üzerindeki LED'in parlaklığı PWM ile değişir. Kart da kendi **dahili sıcaklık sensörünü**
ve besleme voltajını sürekli bilgisayara yollar. Tüm ölçümler ve buton kayıtları **TinyDB**'de (NoSQL) saklanır.

Ekran bir **laboratuvar ölçüm cihazı** gibidir: kameranın altında ibreli LED kadranı, osiloskop tarzı canlı
sıcaklık grafiği ve maske önizlemesi vardır; nesnenin arkasında renkli bir iz kalır.
* **Renk modları (1-5):** kırmızı, yeşil, mavi, beyaz, siyah; ya da fareyle tıklanan herhangi bir renk.
* **El modu (6):** cilt rengiyle el bulunur, **parmaklar sayılır**; el sağa-sola gidince LED değişir,
  **yumruk yapınca LED söner**.
* Program kapanınca tarayıcıda o oturumun **"Deney Raporu"** (HTML) açılır: özet, grafikler, kayıtlar.

| Gereksinim | Karşılığı |
|---|---|
| Kamera | OpenCV: HSV renk maskesi ile nesne takibi, YCrCb cilt maskesi + dışbükey örtü ile el algılama ve parmak sayma |
| STM32 | PC → kart: PWM parlaklık komutu. Kart → PC: iç sıcaklık sensörü (ADC), VDDA, buton sayacı |
| NoSQL | TinyDB – JSON doküman veri tabanı (`olcumler` ve `kayitlar` tabloları), sorgu (Query) ile arama |
| venv | `venv` sanal ortam |
| requirements.txt | sürümleriyle |

## Dosyalar
```
src/uygulama.py   ana uygulama (renk takibi, kamera döngüsü)
src/el.py         el modu: cilt algılama, parmak sayma
src/gosterge.py   ölçüm cihazı ekranı: kadran, canlı grafik, nesne izi
src/rapor_html.py oturum sonu HTML deney raporu
src/kart.py       NUCLEO ile seri haberleşme (+ sahte kart)
src/depo.py       TinyDB işlemleri
src/grafik.py     tüm kayıtlardan matplotlib grafiği (elle çalıştırılır)
firmware/RenkLed/              STM32CubeIDE projesi (HAL, C)
   RenkLed.ioc                 CubeMX ayarları (TIM2 PWM, ADC1, LPUART1)
   Core/Src/main.c             kart programı
firmware/RenkLed.bin           hazır derlenmiş dosya
```

## Hızlı başlatma (tek tık)
`calistir.bat` dosyasına çift tıklayın. Sırasıyla: Python yoksa kurar (winget / python.org, yönetici izni gerekmez),
`venv` + `requirements.txt` kurar, STM32 kartı programlar (ST-LINK ya da NOD_G491RE diskine kopyalayarak),
`src/uygulama.py`'yi açar; program kapanınca HTML deney raporu tarayıcıda açılır.

## Kurulum (Windows)
```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Kart yazılımı (STM32CubeIDE + HAL)
| Çevre birimi | Ayar | Görevi |
|---|---|---|
| TIM2 CH1 (PA5) | PWM, 170 MHz / 170 / 1000 = 1 kHz | LD2 LED parlaklığı |
| ADC1 | 12 bit, dahili sıcaklık sensörü + VREFINT, 640.5 cycle örnekleme | çip sıcaklığı ve VDDA |
| LPUART1 (PA2/PA3) | 115200 8N1, kesme ile alma | bilgisayarla haberleşme |
| GPIO PC13 | giriş | B1 butonu |

Sıcaklık, çipin fabrikada yazılmış kalibrasyon değerleri (TS_CAL1 @30 °C, TS_CAL2 @130 °C) ile 0.1 °C hassasiyette hesaplanır.

**CubeIDE ile açma (STM32CubeIDE 2.x):** `File > STM32 Project Create/Import > Import STM32 Project > STM32 CMake Project` →
Project name: `RenkLed`, Source directory: `firmware/RenkLed` → Next → MCU: **STM32G491RETx** → Finish.
Sonra `Project > Build All` (0 error, 0 warning) ve **Run** (yeşil ok) ile karta yüklenir.
`RenkLed.ioc` dosyası pin/saat ayarlarının CubeMX karşılığıdır (STM32CubeMX ile açılabilir).

**Hızlı yol:** kartı tak → "NOD_G491RE" sürücüsüne `firmware/RenkLed.bin` dosyasını kopyala.
LED yavaşça yanıp söner (açılış animasyonu) ve kart hazır olur.

## Çalıştırma
```powershell
python src/uygulama.py         # kart bağlı
python src/uygulama.py --sim   # kart yok, SPACE = buton
python src/grafik.py           # istatistik + data/grafik.png
```
Tuşlar: `1` kırmızı, `2` yeşil, `3` mavi, `4` beyaz, `5` siyah, `6` **el modu**, **fareyle nesneye tıkla** = o nesnenin rengini takip et, `ESC` çıkış (rapor açılır).

**Demo:** Kırmızı bir nesneyi kameranın önünde soldan sağa gezdir → LED'in parlaklığı artar.
Karttaki mavi butona bas → o anki görüntü `data/resimler/` klasörüne, bilgileri veri tabanına kaydedilir.
Sonunda `python src/grafik.py` ile sıcaklık ve parlaklık grafiği gösterilir.

## Seri protokol
```
PC  -> kart : P<0-100>        örn. P75  (LED %75)
PC  -> kart : R               buton sayacını sıfırla
kart -> PC  : S,<°C>,<mV>     örn. S,33.4,3298  (her saniye)
kart -> PC  : B,<n>           butona n. kez basıldı
kart -> PC  : HELLO,G491      açılış
```

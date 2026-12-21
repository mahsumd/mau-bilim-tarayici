# MAÜ Bilim tarayıcısı

> **Önemli:** artuklu.edu.tr, GitHub'ın yurt dışındaki sunucularına yanıt vermiyor. Bu yüzden günlük tarama Türkiye'deki bir bilgisayarda çalışır: `tarayici.py`, `requirements.txt` ve `yerel/` klasöründeki dosyalar aynı klasöre konup `KUR.bat` bir kez çalıştırılır (yönetici izni gerekmez). Ayrıntı: `yerel/OKUBENI.txt`.

Her gün sabah artuklu.edu.tr'deki **etkinlik**, **duyuru** ve **haber** sayfalarını tarar,
bilimsel faaliyet olabilecekleri `veri/adaylar.json` dosyasına yazar.

Hiçbir şey siteye kendiliğinden eklenmez. Yönetici:

1. Bu depodaki `veri/adaylar.json` dosyasını indirir (dosyayı açıp **Download raw file**).
2. MAÜ Bilim yönetim panelinde **Üniversite sitesinden gelenler** sayfasına yükler.
3. Her öğeyi inceler: **Taslak olarak aç** derse faaliyet düzenleyicisi dolu açılır, kaydedince siteye girer; **Yoksay** derse bir daha gösterilmez.

## Çalışma düzeni

- `.github/workflows/tara.yml` her gün 06.17'de (Türkiye saati) çalışır. **Actions → artuklu.edu.tr taraması → Run workflow** ile elle de çalıştırılabilir.
- İstekler arasında 1,5 saniye beklenir; her listeden yalnızca ilk 2 sayfa okunur.
- Daha önce görülen sayfalar yeniden okunmaz. 150 günden eski ve geçmiş öğeler dosyadan düşer.
- Duyuru ve haberlerden yalnızca başlığında sempozyum, kongre, panel, çalıştay, konferans, seminer, söyleşi gibi sözcükler geçenler alınır; ilan, sınav, kayıt, burs gibi duyurular alınmaz (`tarayici.py` içindeki `ANAHTAR` ve `DISLA`).

## Elle çalıştırma

```
pip install -r requirements.txt
python tarayici.py --sayfa 3
```

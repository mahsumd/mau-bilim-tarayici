"""artuklu.edu.tr tarayıcısı.

Üniversitenin sitesindeki etkinlik, duyuru ve haber sayfalarını tarar; bilimsel
faaliyet olabilecekleri veri/adaylar.json dosyasına yazar. Bu dosya MAÜ Bilim
yönetim panelindeki "Üniversite sitesinden gelenler" sayfasına yüklenir. Hiçbir
öğe siteye kendiliğinden eklenmez: yönetici her birini inceleyip onaylar.

Çalıştırma:  python tarayici.py            (veri/adaylar.json günceller)
             python tarayici.py --sayfa 3  (her listeden kaç sayfa okunacağı)
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

KOK = "https://www.artuklu.edu.tr"
LISTELER = {"etkinlik": "/etkinlikler", "duyuru": "/duyurular", "haber": "/haberler"}
DOSYA = Path(__file__).parent / "veri" / "adaylar.json"
SAKLA_GUN = 150  # bu kadar günden eski ve geçmiş öğeler dosyadan düşer
BEKLE = 1.5      # istekler arası saniye; üniversitenin sunucusunu yormamak için
OTURUM = requests.Session()
OTURUM.headers["User-Agent"] = "MAU-Bilim-tarayici/1.0 (+https://github.com/mahsumd/mau-bilim-tarayici)"

AYLAR = {a: i + 1 for i, a in enumerate(
    "ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık".split())}
AY_RE = "|".join(AYLAR)

# Duyuru ve haberlerden yalnızca bilimsel faaliyet olabilenler alınır.
ANAHTAR = re.compile(
    r"sempozyum|kongre|konferans|panel|çalıştay|calistay|seminer|söyleşi|soylesi|atölye|atolye|"
    r"workshop|çalıştayı|konuşma|bilim kafe|toplantı|forum|zirve|kolokyum|eğitim programı|"
    r"sergi|fuar|ders|webinar|bilgilendirme|tanıtım günü|kariyer günü|anma|tören", re.I)
# Bunlar faaliyet değildir (ilan, sonuç, kayıt vb.).
DISLA = re.compile(
    r"ilan|sonuç|sonuc|kayıt işlemleri|kesin kayıt|yerleştirme|kontenjan|ihale|sınav|sinav|"
    r"burs|personel alım|öğretim elemanı|öğretim üyesi alım|muafiyet|akademik takvim|"
    r"dergisinin|sayısı yayımlandı|başsağlığı|vefat", re.I)

KATEGORI = [("sempozyum", r"sempozyum"), ("kongre", r"kongre"), ("calistay", r"çalıştay|calistay|workshop|atölye"),
            ("panel", r"panel"), ("konferans", r"konferans|seminer|söyleşi|kolokyum|konuşma|bilim kafe|webinar")]


def kucuk(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


def getir(yol):
    for deneme in range(3):
        try:
            r = OTURUM.get(urljoin(KOK, yol), timeout=30)
            r.raise_for_status()
            r.encoding = r.encoding or "utf-8"
            time.sleep(BEKLE)
            return BeautifulSoup(r.text, "html.parser")
        except requests.RequestException as hata:
            print(f"  ! {yol}: {hata}", file=sys.stderr)
            time.sleep(5 * (deneme + 1))
    return None


def temiz(s):
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip()


def kimlik(url):
    return hashlib.sha1(url.split("?")[0].rstrip("/").encode()).hexdigest()[:12]


def liste(tur, sayfa_sayisi):
    """Bir listenin ilk sayfalarındaki bağlantıları ve kısa bilgilerini döndürür."""
    yol, bulunan = LISTELER[tur], {}
    for n in range(1, sayfa_sayisi + 1):
        s = getir(f"{yol}?page={n}" if n > 1 else yol)
        if not s:
            break
        once = len(bulunan)
        for a in s.select(f'a[href*="/tr/{yol.strip("/")}/"]'):
            url = urljoin(KOK, a["href"].split("#")[0])
            kart = a
            for _ in range(5):  # bağlantıyı içeren kartı bul
                if kart.parent is None:
                    break
                kart = kart.parent
                if len(temiz(kart.get_text(" "))) > 40:
                    break
            metin = temiz(kart.get_text(" "))
            b = bulunan.setdefault(url, {"url": url, "liste": ""})
            if len(metin) > len(b["liste"]):
                b["liste"] = metin[:400]
        if len(bulunan) == once:
            break
    return list(bulunan.values())


def tarih_bul(metin, yil_ipucu):
    """Metindeki ilk "3-4 Haziran 2027" / "26 Aralık 2026" / "12.01.2027" biçimli tarihi bulur."""
    k = kucuk(metin)
    m = re.search(rf"(\d{{1,2}})\s*(?:[-–]\s*(\d{{1,2}})\s*)?({AY_RE})\s*(\d{{4}})?", k)
    if m:
        g1, g2, ay, yil = int(m[1]), m[2], AYLAR[m[3]], int(m[4]) if m[4] else yil_ipucu(AYLAR[m[3]])
        try:
            bas = dt.date(yil, ay, g1)
            bit = dt.date(yil, ay, int(g2)) if g2 else bas
            return bas.isoformat(), bit.isoformat()
        except ValueError:
            pass
    m = re.search(r"(\d{1,2})[./](\d{1,2})[./](\d{4})", k)
    if m:
        try:
            d = dt.date(int(m[3]), int(m[2]), int(m[1])).isoformat()
            return d, d
        except ValueError:
            pass
    return "", ""


def yil_tahmini(bugun):
    def tahmin(ay):  # yılı yazılmamış etkinlik tarihleri: yakın gelecekteki ay
        return bugun.year + 1 if ay < bugun.month - 2 else bugun.year
    return tahmin


def detay(tur, oge, bugun):
    s = getir(oge["url"])
    if not s:
        return None
    kap = s.select_one(".detail-right") or s.select_one(".c-layout-sidebar-content") or s.body
    baslik = temiz((kap.select_one("h1, h2, h3") or s.find("title")).get_text(" "))
    paragraflar = [temiz(p.get_text(" ")) for p in kap.select("p")]
    paragraflar = [p for p in paragraflar if len(p) > 25 and not p.lower().startswith("web sayfası")]
    yayin = ""
    m = re.search(r"Eklenme Tarihi:\s*(\d{1,2})\.(\d{1,2})\.(\d{4})", kap.get_text(" "))
    if m:
        yayin = f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"
    elif tur == "haber":
        m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", oge["liste"])
        if m:
            yayin = f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"

    saat = yer = ""
    zaman = kap.select_one(".gunun-zamani")
    if zaman:
        z = temiz(zaman.get_text(" "))
        m = re.search(r"(\d{1,2})[:.](\d{2})", z)
        saat = f"{int(m[1]):02d}:{m[2]}" if m else ""
    m = re.search(r"SAAT\s*:\s*(\d{1,2})[:.](\d{2})\s*,?\s*(.*)", oge["liste"], re.I)
    if m:
        saat = saat or f"{int(m[1]):02d}:{m[2]}"
        yer = temiz(re.split(r"\s\d{1,2}\s+(?:" + AY_RE + r")\b|DETAYLAR", m[3], flags=re.I)[0])[:120]

    metin = " ".join(paragraflar)
    bas, bit = tarih_bul(" ".join([baslik, metin[:1500]]), yil_tahmini(bugun))
    if not bas and zaman:  # etkinlik sayfasındaki "3 / Haziran Perşembe" kutusu
        bas, bit = tarih_bul(temiz(zaman.get_text(" ")), yil_tahmini(bugun))
    if tur == "haber" and not bas:
        bas = bit = yayin

    gorsel = ""
    for img in kap.select("img"):
        src = img.get("src") or ""
        if "/upload/" in src:
            gorsel = urljoin(KOK, re.sub(r"_t\d+x\d+(?=\.\w+$)", "", src))
            break
    if not gorsel:
        og = s.select_one('meta[property="og:image"]')
        if og and len(og.get("content", "")) > 12:
            gorsel = urljoin(KOK, og["content"])

    kat = "etkinlik"
    for k, desen in KATEGORI:
        if re.search(desen, kucuk(baslik)):
            kat = k
            break
    web = ""
    for a in kap.select("a[href]"):
        h = a["href"]
        if h.startswith("http") and "facebook" not in h and "twitter" not in h and "google" not in h:
            web = h
            break

    return {
        "id": kimlik(oge["url"]), "tur": tur, "url": oge["url"], "baslik": baslik,
        "kategori": kat, "bas": bas, "bit": bit or bas, "saat": saat, "yer": yer,
        "yayin": yayin, "gorsel": gorsel, "web": web,
        "ozet": " ".join(paragraflar[:2])[:600], "metin": paragraflar[:12],
        "goruldu": bugun.isoformat(),
    }


def faaliyet_mi(tur, oge):
    if tur == "etkinlik":
        return True
    b = oge["liste"]
    return bool(ANAHTAR.search(b)) and not DISLA.search(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sayfa", type=int, default=2, help="her listeden okunacak sayfa sayısı")
    ap.add_argument("--hepsi", action="store_true", help="daha önce görülenleri de yeniden oku")
    ap.add_argument("--kayit", help="çıktıyı bu dosyaya yaz (zamanlanmış görev için)")
    a = ap.parse_args()
    if a.kayit:
        sys.stdout = sys.stderr = open(Path(__file__).parent / a.kayit, "w", encoding="utf-8")
        print("Başladı:", dt.datetime.now().isoformat(timespec="seconds"))
    bugun = dt.date.today()

    eski = {}
    if DOSYA.exists():
        try:
            eski = {x["id"]: x for x in json.loads(DOSYA.read_text("utf-8")).get("ogeler", [])}
        except (ValueError, KeyError):
            eski = {}

    yeni, okunan = 0, 0
    for tur in LISTELER:
        print(f"{tur}: liste okunuyor")
        bulunan = liste(tur, a.sayfa)
        okunan += len(bulunan)
        for oge in bulunan:
            i = kimlik(oge["url"])
            if i in eski and not a.hepsi:
                continue
            if not faaliyet_mi(tur, oge):
                continue
            d = detay(tur, oge, bugun)
            if not d or not d["baslik"]:
                continue
            if tur != "etkinlik" and DISLA.search(d["baslik"]):
                continue
            if i in eski:
                d["goruldu"] = eski[i].get("goruldu", d["goruldu"])
            else:
                yeni += 1
                print(f"  + {d['baslik'][:90]}")
            eski[i] = d

    if not okunan:
        sys.exit("artuklu.edu.tr'ye ulaşılamadı; dosya değiştirilmedi.")
    sinir = (bugun - dt.timedelta(days=SAKLA_GUN)).isoformat()
    ogeler = [x for x in eski.values() if max(x.get("bit") or "", x.get("goruldu") or "") >= sinir]
    ogeler.sort(key=lambda x: (x.get("goruldu", ""), x.get("bas", "")), reverse=True)
    DOSYA.parent.mkdir(exist_ok=True)
    if DOSYA.exists():
        try:
            if json.loads(DOSYA.read_text("utf-8")).get("ogeler") == ogeler:
                print(f"Değişiklik yok: dosyada {len(ogeler)} öğe.")
                return
        except ValueError:
            pass
    DOSYA.write_text(json.dumps({
        "surum": 1, "kaynak": "artuklu.edu.tr", "tarih": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "ogeler": ogeler,
    }, ensure_ascii=False, indent=1), "utf-8")
    print(f"Bitti: {yeni} yeni öğe, dosyada {len(ogeler)} öğe.")


if __name__ == "__main__":
    main()

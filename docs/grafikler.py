"""sonuclar-azure klasöründeki ölçümlerden rapor grafiklerini üretir."""
import json
import statistics as st
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

KOK = Path(__file__).resolve().parent.parent
VERI, IMG = KOK / "sonuclar-azure", KOK / "docs" / "img"
YONTEM = {"vm": ("Sanal makine", "#2a78d6"), "konteyner": ("Konteyner", "#eb6834"), "serverless": ("Serverless", "#1baf7a")}
YUK = {"az": "Az (5 kullanıcı)", "orta": "Orta (25 kullanıcı)", "yogun": "Yoğun (100 kullanıcı)"}
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "axes.titlelocation": "left", "axes.titleweight": "bold"})


def ortanca(y, k, *yol):
    d = []
    for t in (1, 2, 3):
        x = json.loads((VERI / f"{y}-{k}-{t}.json").read_text())
        for a in yol:
            x = x[a]
        d.append(x)
    return st.median(d)


def cubuk(gruplar, deger, baslik, alt, dosya, bicim):
    fig, ax = plt.subplots(figsize=(8, 3.7))
    for i, (y, (ad, renk)) in enumerate(YONTEM.items()):
        b = ax.bar([g + (i - 1) * 0.27 for g in range(len(gruplar))], [deger(y, k) for k in gruplar], 0.24, color=renk, label=ad)
        ax.bar_label(b, fmt=bicim, padding=2)
    ax.set_xticks(range(len(gruplar)), gruplar.values() if isinstance(gruplar, dict) else gruplar)
    ax.set_yticks([]); ax.spines["left"].set_visible(False)
    ax.set_title(baslik, pad=30); ax.text(0, 1.05, alt, transform=ax.transAxes, color="#555")
    ax.legend(frameon=False, loc="upper left", ncols=3, bbox_to_anchor=(0, -0.1))
    fig.savefig(IMG / dosya, dpi=170, bbox_inches="tight"); plt.close(fig)


cubuk(YUK, lambda y, k: ortanca(y, k, "listele", "p95"), "Sanal makine her yükte en hızlısı, serverless yaklaşık iki kat yavaş",
      "Not listeleme, p95 yanıt süresi (ms), üç turun ortancası", "yanit-suresi.png", "%.0f")

fig, ax = plt.subplots(figsize=(8, 3.7))
for y, (ad, renk) in YONTEM.items():
    n = [(float(a.split()[0]), int(a.split()[1])) for a in (VERI / f"olcek-{y}.txt").read_text().splitlines()]
    ax.step([0] + [a for a, _ in n] + [40], [0] + [b for _, b in n] + [n[-1][1]], where="post", color=renk, lw=2.2)
    ax.text(40.5, n[-1][1], f"{ad}: {n[-1][1]}", va="center")
ax.set_xlim(0, 40); ax.set_ylim(0, 42); ax.set_xlabel("Yük başladıktan sonra geçen süre (sn)"); ax.set_ylabel("Cevap veren kopya")
ax.set_title("Serverless 5 saniyede 38 kopyaya, konteyner 32 saniyede 5 kopyaya çıktı", pad=12)
fig.savefig(IMG / "olceklenme.png", dpi=170, bbox_inches="tight"); plt.close(fig)

# Belgium Central liste fiyatları (Azure Retail Prices API, Aralık 2026), saniyede 10 istek, tek kopya
def aylik(y, saat):
    s, istek = saat * 3600, saat * 36000
    if y == "vm":
        return (0.104 + 0.005) * 730 + 2.4
    if y == "konteyner":
        return max(0, s - 180e3) * 31e-6 + max(0, 2 * s - 360e3) * 4e-6 + max(0, istek - 2e6) * 0.52e-6 + 0.1666 * 365 / 12
    return max(0, 2 * s - 100e3) * 34e-6 + max(0, istek - 250e3) * 0.5e-6

SAAT = {30: "Günde 1 saat trafik", 240: "Günde 8 saat trafik", 730: "Kesintisiz trafik"}
cubuk(SAAT, aylik, "Az trafikte serverless ve konteyner, sürekli trafikte sanal makine ucuz",
      "Aylık tahmini maliyet (USD), veritabanı hariç, saniyede 10 istek", "maliyet-tahmini.png", "%.0f")
for h in SAAT:
    print(h, {y: round(aylik(y, h), 2) for y in YONTEM})
for k in YUK:
    print(k, {y: (ortanca(y, k, "istekSaniye"), ortanca(y, k, "listele", "medyan"), ortanca(y, k, "listele", "p95"), ortanca(y, k, "listele", "p99"), ortanca(y, k, "ekle", "p95"), max(json.loads((VERI/f"{y}-{k}-{t}.json").read_text())["hataYuzde"] for t in (1,2,3))) for y in YONTEM})

#!/bin/bash
# Yük testi (3 tur) ve ölçeklenme testi. Azure'daki test makinesinde çalışır.
cd "$(dirname "$0")" || exit 1
export K6_NO_USAGE_REPORT=true
SANIYE=${SANIYE:-60}; ARA=${ARA:-20}; TUR=${TUR:-3}; SOGUMA=${SOGUMA:-600}; OLCEK_SANIYE=${OLCEK_SANIYE:-180}
declare -A ADRES=(
  [vm]=${VM_URL:-http://74.152.67.52}
  [konteyner]=${KONTEYNER_URL:-https://notlar-konteyner.yellowsand-37458ef9.belgiumcentral.azurecontainerapps.io}
  [serverless]=${SERVERLESS_URL:-https://notlar-serverless-emre34.azurewebsites.net}
)
if [ ! -x ./k6 ]; then
  curl -sSfL https://github.com/grafana/k6/releases/download/v1.3.0/k6-v1.3.0-linux-amd64.tar.gz | tar xz --strip 1 || exit 1
fi
rm -rf sonuclar; mkdir -p sonuclar
for t in $(seq "$TUR"); do
  for yuk in az orta yogun; do
    for y in vm konteyner serverless; do
      echo "[$(date +%H:%M:%S)] tur $t/$TUR $y $yuk"
      ./k6 run -q -e URL="${ADRES[$y]}" -e YONTEM="$y" -e YUK="$yuk" -e SANIYE="$SANIYE" yuk.js 2>>sonuclar/uyarilar.txt
      [ -f "sonuclar/$y-$yuk.json" ] && mv "sonuclar/$y-$yuk.json" "sonuclar/$y-$yuk-$t.json"
      sleep "$ARA"
    done
  done
done
for y in konteyner serverless vm; do
  echo "[$(date +%H:%M:%S)] $y ölçeklenme testi, önce $SOGUMA sn soğuma"
  sleep "$SOGUMA"
  ./k6 run -q -e URL="${ADRES[$y]}" -e SANIYE="$OLCEK_SANIYE" --log-format raw --console-output "sonuclar/ham-$y.txt" olcek.js >/dev/null 2>>sonuclar/uyarilar.txt
  sort -n "sonuclar/ham-$y.txt" | awk '!g[$2]++ {n++; print $1, n, $2}' > "sonuclar/olcek-$y.txt"
  rm -f "sonuclar/ham-$y.txt"
done
python3 - <<'P'
import glob, json
print("\nyontem,yuk,tur,istek_sn,hata_yuzde,health_med,health_p95,listele_med,listele_p95,listele_p99,ekle_med,ekle_p95")
sira = {"vm": 0, "konteyner": 1, "serverless": 2, "az": 0, "orta": 1, "yogun": 2}
ds = []
for f in glob.glob("sonuclar/*.json"):
    d = json.load(open(f)); d["tur"] = f[:-5].split("-")[-1]; ds.append(d)
for d in sorted(ds, key=lambda d: (sira[d["yontem"]], sira[d["yuk"]], d["tur"])):
    s, l, e = d["saglik"], d["listele"], d["ekle"]
    print(d["yontem"], d["yuk"], d["tur"], d["istekSaniye"], d["hataYuzde"], s["medyan"], s["p95"], l["medyan"], l["p95"], l["p99"], e["medyan"], e["p95"], sep=",")
print("\nolceklenme (saniye, kopya sayisi)")
for y in ("vm", "konteyner", "serverless"):
    try:
        print(y, " ".join(":".join(x.split()[:2]) for x in open(f"sonuclar/olcek-{y}.txt")))
    except FileNotFoundError:
        print(y, "yok")
P
echo "uyari sayisi: $(grep -c . sonuclar/uyarilar.txt)"
echo "OLCUM BITTI"

#!/bin/bash
# Cold start ölçümü: her denemeden önce uygulama boşta bırakılır.
# İlk istek soğuk, hemen ardından gelen beş isteğin ortancası sıcak süredir.
DENEME=${DENEME:-5}; BEKLE=${BEKLE:-1200}
declare -A ADRES=(
  [konteyner]=${KONTEYNER_URL:-https://notlar-konteyner.yellowsand-37458ef9.belgiumcentral.azurecontainerapps.io}
  [serverless]=${SERVERLESS_URL:-https://notlar-serverless-emre34.azurewebsites.net}
)
sure() { curl -s -o /dev/null -m 120 -w '%{http_code} %{time_total}' "$1/health"; }
echo "yontem,deneme,kod,soguk_sn,sicak_sn"
for d in $(seq "$DENEME"); do
  sleep "$BEKLE"
  for y in konteyner serverless; do
    read -r kod soguk <<< "$(sure "${ADRES[$y]}")"
    sicak=$(for _ in 1 2 3 4 5; do sure "${ADRES[$y]}" | cut -d' ' -f2; echo; done | grep . | sort -n | sed -n 3p)
    echo "$y,$d,$kod,$soguk,$sicak"
  done
done
echo "SOGUK BITTI"

// Üç yöntemi aynı yükle ölçer.
// Kullanım: k6 run -e URL=https://... -e YONTEM=konteyner -e YUK=az testler/yuk.js
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter, Trend } from 'k6/metrics';

const KULLANICI = { az: 5, orta: 25, yogun: 100 };
const SANIYE = Number(__ENV.SANIYE || 60);
const URL = (__ENV.URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');
const YONTEM = __ENV.YONTEM || 'yerel';
const YUK = __ENV.YUK || 'az';

if (!KULLANICI[YUK]) throw new Error('YUK az, orta ya da yogun olmalı');

export const options = {
  vus: KULLANICI[YUK],
  duration: `${SANIYE}s`,
  setupTimeout: '120s',
  summaryTrendStats: ['avg', 'med', 'p(95)', 'p(99)', 'max'],
};

const saglik = new Trend('saglik', true); // veritabanına gitmez
const listele = new Trend('listele', true); // veritabanından okur
const istek = new Counter('olcum_istek'); // ısınma istekleri sayılmaz
const ekle = new Trend('ekle', true); // veritabanına yazar
const JSON_BASLIK = { headers: { 'Content-Type': 'application/json' } };

// Isınma: cold start bu ölçüme karışmasın diye uygulama önce uyandırılır.
export function setup() {
  let tamam = 0;
  for (let i = 0; i < 40 && tamam < 5; i++) {
    const r = http.get(`${URL}/notes`, { timeout: '60s' });
    if (r.status === 200) tamam++;
    else sleep(2);
  }
  if (tamam < 5) throw new Error(`${URL} hazır değil, adresi ve uygulamayı kontrol et`);
}

export default function () {
  let adet = 2;
  const s = http.get(`${URL}/health`);
  if (check(s, { 'health 200': (r) => r.status === 200 })) saglik.add(s.timings.duration);

  const l = http.get(`${URL}/notes`);
  if (check(l, { 'liste 200': (r) => r.status === 200 })) listele.add(l.timings.duration);

  // Her 5 turda bir not eklenir ve hemen silinir, tablo büyümez.
  if (__ITER % 5 === 0) {
    const e = http.post(`${URL}/notes`, JSON.stringify({ title: 'yuk testi', content: YONTEM }), JSON_BASLIK);
    adet++;
    if (check(e, { 'ekleme 201': (r) => r.status === 201 })) {
      ekle.add(e.timings.duration);
      adet++;
      const d = http.del(`${URL}/notes/${e.json('id')}`);
      check(d, { 'silme 204': (r) => r.status === 204 });
    }
  }
  istek.add(adet);
  sleep(0.3);
}

export function handleSummary(data) {
  const al = (ad) => (data.metrics[ad] ? data.metrics[ad].values : {});
  const ms = (x) => (x === undefined ? null : Math.round(x));
  const kisa = (ad) => {
    const v = al(ad);
    return { ort: ms(v.avg), medyan: ms(v.med), p95: ms(v['p(95)']), p99: ms(v['p(99)']), enUzun: ms(v.max) };
  };
  if (!data.metrics.olcum_istek) {
    return { stdout: `\nTEST YAPILAMADI: ${YONTEM} cevap vermedi, sonuç kaydedilmedi.\n` };
  }
  const kontrol = al('checks');
  const sonuc = {
    yontem: YONTEM,
    yuk: YUK,
    kullanici: KULLANICI[YUK],
    zaman: new Date().toISOString(),
    istekSayisi: al('olcum_istek').count || 0,
    istekSaniye: Math.round(((al('olcum_istek').count || 0) / SANIYE) * 10) / 10,
    hataYuzde: kontrol.rate === undefined ? 100 : Math.round((1 - kontrol.rate) * 10000) / 100,
    saglik: kisa('saglik'),
    listele: kisa('listele'),
    ekle: kisa('ekle'),
  };
  const satir =
    `\nSONUC ${YONTEM} / ${YUK} (${sonuc.kullanici} kullanici): ` +
    `${sonuc.istekSaniye} istek/sn, hata %${sonuc.hataYuzde}, ` +
    `listele p95 ${sonuc.listele.p95} ms, health p95 ${sonuc.saglik.p95} ms\n`;
  return {
    stdout: satir,
    [`sonuclar/${YONTEM}-${YUK}.json`]: JSON.stringify(sonuc, null, 2),
  };
}

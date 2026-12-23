// Ani yükte kaç kopyanın ne zaman devreye girdiğini kaydeder.
import http from 'k6/http';
import { sleep } from 'k6';

const URL = (__ENV.URL || 'http://127.0.0.1:8000').replace(/\/+$/, '');
export const options = { vus: 100, duration: `${Number(__ENV.SANIYE || 180)}s` };

const gorulen = {}; // her sanal kullanıcı gördüğü yeni kopyayı bir kez yazar

export function setup() {
  return { basla: Date.now() };
}

export default function (veri) {
  const r = http.get(`${URL}/health`, { timeout: '60s' });
  if (r.status === 200) {
    const kopya = r.json('instance');
    if (!gorulen[kopya]) {
      gorulen[kopya] = true;
      console.log(`${((Date.now() - veri.basla) / 1000).toFixed(1)} ${kopya}`);
    }
  }
  http.get(`${URL}/notes`, { timeout: '60s' });
  sleep(0.1);
}

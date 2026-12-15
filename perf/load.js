// Performance gate run by the pipeline against dev before anything reaches prod.
// Fails the build if the thresholds aren't met.
import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE = __ENV.BASE_URL;

export const options = {
  scenarios: {
    steady: { executor: 'constant-vus', vus: 10, duration: '60s' },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],          // under 1% errors
    http_req_duration: ['p(95)<400'],        // 95% of requests under 400 ms
    checks: ['rate>0.99'],
  },
};

export default function () {
  const live = http.get(`${BASE}/api/live`);
  check(live, { 'live 200': (r) => r.status === 200 });
  const stats = http.get(`${BASE}/api/stats`);
  check(stats, { 'stats 200': (r) => r.status === 200, 'stats has count': (r) => r.json('count') !== undefined });
  sleep(0.5);
}

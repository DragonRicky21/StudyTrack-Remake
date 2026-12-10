// k6: execute ONLY against the disposable local Compose service.
import http from 'k6/http';
import { check, sleep, fail } from 'k6';
import { Trend } from 'k6/metrics';
const base = __ENV.BASE_URL || 'http://127.0.0.1:8000';
if (!/^http:\/\/(127\.0\.0\.1|localhost):8000$/.test(base)) throw new Error('Disposable localhost only');
const dashboard = new Trend('dashboard_api_ms', true);
const create = new Trend('create_api_ms', true);
const plan = new Trend('plan_api_ms', true);
export const options = { vus: 3, duration: '20s', setupTimeout: '120s', thresholds: {
  checks: ['rate==1'], http_req_failed: ['rate==0'], dashboard_api_ms: ['max<2000'], create_api_ms: ['max<1000'], plan_api_ms: ['max<8000']
} };
const headers = {'Content-Type': 'application/json'};
const post = (url, data) => http.post(base + url, JSON.stringify(data), {headers});
const task = n => ({course:'LOAD TEST',title:`Assignment ${n}`,due_date:'2027-01-01',estimated_minutes:60,difficulty:'Medium'});
export function setup() {
  const run = `${Date.now()}-${Math.floor(Math.random()*100000)}`;
  const users = [];
  for (let i=0;i<3;i++) {
    const user = {email:`load-${run}-${i}@example.test`,password:`Load-only-${run}-password`};
    if (post('/api/register', {name:'Load test',...user}).status !== 201) fail('Registration failed');
    for(let n=0;n<500;n++) if(post('/api/assignments',task(n)).status !== 201) fail('Seed failed');
    users.push(user);
  }
  return users;
}
export default function(users) {
  const user = users[__VU-1];
  const login = post('/api/login',user);
  if(!check(login, {'login success': r=>r.status===200})) return;
  const list = http.get(base+'/api/assignments');
  dashboard.add(list.timings.duration);
  check(list, {'500 records': r=>r.status===200 && r.json().length===500});
  const result = post('/api/assignments',task(`temporary-${__ITER}`));
  create.add(result.timings.duration);
  if(check(result, {'creation success': r=>r.status===201})) {
    const id=result.json('id');
    check(http.del(base+`/api/assignments/${id}`),{'cleanup success':r=>r.status===200});
  }
  const response=post('/api/plan',{available_minutes:90,allow_external_ai:false});
  plan.add(response.timings.duration);
  check(response,{'bounded plan':r=>r.status===200 && r.json('items').reduce((s,x)=>s+x.minutes,0)<=90});
  sleep(1);
}

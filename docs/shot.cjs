// Usage: API=http://localhost:8001 WEB=http://localhost:5174 NODE_PATH=$(npm root -g) node docs/shot.cjs <path> <out.png> [width] [height] [phone]
const { chromium } = require('playwright');
(async () => {
  const [,, path, out, w, h, phone] = process.argv;
  const API = process.env.API || 'http://localhost:8000', WEB = process.env.WEB || 'http://localhost:5173';
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: +(w || 1440), height: +(h || 900) } });
  const r = await (await fetch(`${API}/api/auth/verify`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ login: phone || '9000000000', code: '123456' }) })).json();
  await p.goto(`${WEB}/sign-in`);
  await p.evaluate((t) => localStorage.setItem('eh_token', t), r.token);
  await p.goto(`${WEB}${path}`); await p.waitForTimeout(1800);
  await p.screenshot({ path: out, fullPage: true }); await b.close();
})();

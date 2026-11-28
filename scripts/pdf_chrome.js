// Print an SVG to PDF at an exact paper size using headless Chrome DevTools.
// Requires Node.js 18+ (global fetch/WebSocket) and a Chrome executable.
// Usage: node pdf_chrome.js <svg> <pdf> <width_mm> <height_mm>
const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const { spawn } = require('child_process');

const svgFile = process.argv[2];
const pdfFile = process.argv[3];
const wMM = parseFloat(process.argv[4]);
const hMM = parseFloat(process.argv[5]);
const CHROME = process.env.CHROME_BIN;

(async () => {
  if (!CHROME || !fs.existsSync(CHROME)) throw new Error('chrome executable unavailable');
  const server = net.createServer();
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const port = server.address().port;
  await new Promise(r => server.close(r));

  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'zion-pdf-'));
  const child = spawn(CHROME, [
    '--headless=new', '--disable-gpu', '--no-sandbox', '--no-first-run',
    '--remote-debugging-port=' + port, '--user-data-dir=' + profile, 'about:blank'
  ], { stdio: ['ignore', 'pipe', 'pipe'] });

  const sleep = ms => new Promise(r => setTimeout(r, ms));
  try {
    let ready = false;
    for (let i = 0; i < 60; i++) {
      try {
        const r = await fetch(`http://127.0.0.1:${port}/json/version`);
        if (r.ok) { ready = true; break; }
      } catch (e) {}
      await sleep(200);
    }
    if (!ready) throw new Error('CDP endpoint unavailable');

    const target = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json();
    const ws = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

    let id = 0;
    const pending = new Map();
    let resolveLoad;
    const loaded = new Promise(r => resolveLoad = r);
    ws.onmessage = ev => {
      const msg = JSON.parse(ev.data);
      if (msg.method === 'Page.loadEventFired') resolveLoad();
      if (msg.id && pending.has(msg.id)) {
        const p = pending.get(msg.id);
        pending.delete(msg.id);
        msg.error ? p.reject(new Error(JSON.stringify(msg.error))) : p.resolve(msg.result);
      }
    };
    const send = (method, params = {}) => new Promise((resolve, reject) => {
      const i = ++id;
      pending.set(i, { resolve, reject });
      ws.send(JSON.stringify({ id: i, method, params }));
    });

    await send('Page.enable');
    await send('Page.navigate', { url: 'file:///' + path.resolve(svgFile).replace(/\\/g, '/') });
    await Promise.race([loaded, sleep(8000)]);
    const res = await send('Page.printToPDF', {
      printBackground: true,
      paperWidth: wMM / 25.4,
      paperHeight: hMM / 25.4,
      marginTop: 0, marginBottom: 0, marginLeft: 0, marginRight: 0,
      preferCSSPageSize: false,
    });
    fs.writeFileSync(pdfFile, Buffer.from(res.data, 'base64'));
    ws.close();
    console.log('PDF_OK', fs.statSync(pdfFile).size);
  } finally {
    child.kill();
    try { fs.rmSync(profile, { recursive: true, force: true }); } catch (e) {}
  }
})().catch(e => { console.error('PDF_FAIL', e.message); process.exit(1); });

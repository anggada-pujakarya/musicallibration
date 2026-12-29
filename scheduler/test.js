// node scheduler/test.js : runs Code.gs against a small stand-in for Google Sheets and GitHub.
const fs = require('fs'), vm = require('vm'), assert = require('assert');

function world(cells, reply) {
  const w = { cells, calls: [], timers: [], toasts: [], props: { GITHUB_TOKEN: ' secret ' } };
  const range = (r, c, h, n) => ({
    getValues: () => Array.from({ length: h || 1 }, (_, i) => Array.from({ length: n || 1 }, (_, j) => (cells[r - 1 + i] || [])[c - 1 + j] ?? '')),
    setValues(v) { v.forEach((row, i) => row.forEach((x, j) => { (cells[r - 1 + i] ||= [])[c - 1 + j] = x; })); return this; },
    setValue(x) { (cells[r - 1] ||= [])[c - 1] = x; return this; },
    setFontWeight() { return this; },
  });
  const sheet = {
    getLastColumn: () => Math.max(0, ...cells.map((r) => r.length)),
    getRange: range, setFrozenRows() {},
    getDataRange: () => range(1, 1, Math.max(cells.length, 1), Math.max(1, ...cells.map((r) => r.length))),
  };
  const trigger = (fn) => { const t = { fn }; const b = { timeBased: () => b, everyDays: () => b, atHour: (h) => (t.h = h, b), nearMinute: (m) => (t.m = m, b), inTimezone: (z) => (t.z = z, b), create: () => w.timers.push(t) }; return b; };
  const ctx = {
    console, JSON, Date: class extends Date { constructor(...a) { super(...(a.length ? a : ['2026-12-30T01:20:00Z'])); } },
    Utilities: { formatDate: (d, z, f) => { const s = new Date(d.getTime() + 7 * 3600e3).toISOString(); return f === 'yyyy-MM-dd' ? s.slice(0, 10) : s.slice(8, 10) + '-' + s.slice(5, 7) + ' ' + s.slice(11, 16); } },
    SpreadsheetApp: { getActiveSpreadsheet: () => ({ getSheetByName: () => (w.made ? sheet : cells.length ? sheet : null), insertSheet: () => (w.made = true, sheet), toast: (m) => w.toasts.push(m) }) },
    PropertiesService: { getScriptProperties: () => ({ getProperty: (k) => w.props[k] }) },
    LockService: { getDocumentLock: () => ({ waitLock() {}, releaseLock() {} }) },
    ScriptApp: { getProjectTriggers: () => [...w.timers], deleteTrigger: (t) => w.timers.splice(w.timers.indexOf(t), 1), newTrigger: trigger },
    UrlFetchApp: { fetch: (url, o) => { w.calls.push({ url, o }); const [code, text] = reply(url, o); return { getResponseCode: () => code, getContentText: () => text }; } },
  };
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(__dirname + '/Code.gs', 'utf8') + '\nthis.COL = COL;', ctx);
  return Object.assign(w, { ctx });
}

// A fresh sheet: setup makes the header, checks the token and sets three timers, also when it is run twice.
let w = world([], () => [200, '{}']);
w.ctx.setup(); w.ctx.setup();
assert.deepStrictEqual(w.cells[0], Object.values(w.ctx.COL));
assert.deepStrictEqual(w.timers.map((t) => [t.fn, t.h, t.m, t.z]), [['morning', 7, 45, 'Asia/Jakarta'], ['secondTry', 8, 20, 'Asia/Jakarta'], ['getResults', 9, 30, 'Asia/Jakarta'], ['morning', 10, 45, 'Asia/Jakarta']]);

// Finds are sent without the private note, whatever the order of the columns. Unfinished rows wait.
const C = w.ctx.COL;
const cells = [[C.note, C.song, C.artist, C.link], ['private!', 'Kita Lewati Berdua', ' Overnight ', 'https://youtu.be/x'], ['', 'no artist yet', '', ''], ['', '', 1975, '']];
w = world(cells, (url) => (url.includes('raw.') ? [200, JSON.stringify({ made: '2026-12-29T04:50:00+00:00', rows: [
  { typed: ['Overnight', 'Kita Lewati Berdua'], code: 'D1', state: 'already', a_day: 6.3, since: '2026-12-29' },
  { typed: ['1975', ''], code: 'D2', state: 'open', a_day: null, since: '2026-12-29' }] })] : [204, '']));
w.ctx.morning();
const sent = w.calls[0];
assert.strictEqual(sent.url, 'https://api.github.com/repos/anggada-pujakarya/musicallibration/actions/workflows/snapshot.yml/dispatches');
assert.strictEqual(sent.o.headers.Authorization, 'Bearer secret');
const body = JSON.parse(sent.o.payload);
assert.strictEqual(body.ref, 'main'); assert.strictEqual(body.inputs.morning, 'true');
assert.deepStrictEqual(JSON.parse(body.inputs.finds), [{ artist: 'Overnight', song: 'Kita Lewati Berdua', link: 'https://youtu.be/x' }, { artist: '1975', song: '', link: '' }]);
assert(!sent.o.payload.includes('private'));
w.ctx.sendNow();
assert.strictEqual(JSON.parse(w.calls[1].o.payload).inputs.morning, ''); assert(w.toasts[0].startsWith('2 temuan'));

// Results land in the right rows and never touch what the owner typed.
w.ctx.getResults();
assert(w.toasts[1].includes('2 of 2 finds have results (data from 29-12 11:50 WIB)'));
const at = w.ctx.columns(cells[0]);
assert.deepStrictEqual([cells[1][at.code], cells[1][at.state], cells[1][at.perDay]], ['D1', 'Sudah di Top 50 / Already in Top 50', 6.3]);
assert.deepStrictEqual([cells[3][at.code], cells[3][at.perDay]], ['D2', '-']);
assert.strictEqual(cells[2][at.code] ?? '', ''); assert.strictEqual(cells[1][0], 'private!'); assert.strictEqual(cells[1][at.artist], ' Overnight ');

// The second try only starts a run when today's list is missing.
for (const [date, runs] of [['2026-12-30', 0], ['2026-12-29', 1]]) {
  const t = world([[C.artist]], (url) => (url.includes('raw.') ? [200, JSON.stringify({ date })] : [204, '']));
  t.ctx.secondTry();
  assert.strictEqual(t.calls.filter((c) => c.url.endsWith('/dispatches')).length, runs);
}

// Setup proves that the key can really start the job. A key that can only read sets no timers.
let readOnly = world([], (url, o) => (o.method === 'post' ? [403, 'x'] : [200, '{}']));
assert.throws(() => readOnly.ctx.setup(), /Read and write/); assert.strictEqual(readOnly.timers.length, 0);

// Problems are explained, and never show the token.
for (const [code, words] of [[401, 'expired'], [403, 'Read and write'], [404, 'Read and write'], [500, 'HTTP 500']]) {
  const bad = world([[C.artist]], () => [code, 'x']);
  assert.throws(() => bad.ctx.morning(), (e) => e.message.includes(words) && !e.message.includes('secret'));
}
w = world([[C.artist]], () => [204, '']); w.props = {};
assert.throws(() => w.ctx.setup(), /GITHUB_TOKEN/); assert.strictEqual(w.timers.length, 0);
console.log('scheduler: all checks passed');

/**
 * Musicallibration: morning timer and own finds.
 *
 * Lives inside your private Google Sheet (Extensions > Apps Script). It does two things:
 *   1. Starts the daily job on GitHub every morning, because GitHub's own clock is often hours late.
 *   2. Sends the artist, song and link of your finds along, and writes back how each one is doing.
 *
 * Your notes column never leaves the sheet. The rest is public, because the repository is public.
 *
 * Setup: Project Settings > Script Properties > add GITHUB_TOKEN, then run `setup` once.
 * The token is a fine-grained one for this repository only, with "Actions: Read and write". Never write it in this file.
 */

const REPO = 'anggada-pujakarya/musicallibration';
const WORKFLOW = 'snapshot.yml';
const TAB = 'Temuan';
const ZONE = 'Asia/Jakarta';
const MAX_ROWS = 100;
const DATA = 'https://raw.githubusercontent.com/' + REPO + '/data/';

// Columns are found by these names, so they can be moved around. New ones are added at the end.
const COL = {
  artist: 'Artis / Artist',
  song: 'Lagu / Song',
  link: 'Link (opsional / optional)',
  note: 'Catatan pribadi / Private note',
  code: 'Kode / Code',
  state: 'Status',
  perDay: 'Pendengar per hari / Listeners a day',
  since: 'Dicatat / Added',
};

const STATE = {
  open: 'Menunggu / Waiting',
  right: 'Tepat / Right',
  wrong: 'Meleset / Missed',
  already: 'Sudah di Top 50 / Already in Top 50',
  unknown: 'Data kurang / Not enough data',
};

/* ---------------- Pure functions, tested with node ---------------- */

/** {artist: 0, song: 1, ...} from the header row. Columns that are missing are left out. */
function columns(header) {
  const at = {};
  header.forEach(function (h, i) {
    Object.keys(COL).forEach(function (k) {
      if (String(h).trim() === COL[k] && !(k in at)) at[k] = i;
    });
  });
  return at;
}

/** The rows to send: artist, song and link only. A row without an artist is not finished yet. */
function toSend(values) {
  const at = columns(values[0]);
  const text = function (row, k) { return k in at ? String(row[at[k]]).trim() : ''; };
  return values.slice(1)
    .map(function (r) { return { artist: text(r, 'artist'), song: text(r, 'song'), link: text(r, 'link') }; })
    .filter(function (r) { return r.artist; })
    .slice(0, MAX_ROWS);
}

function typedKey(artist, song) {
  return (String(artist).trim() + '|' + String(song).trim()).replace(/\s+/g, ' ').toLowerCase();
}

/** One [code, status, listeners a day, added] per sheet row, or null where there is no answer yet. */
function toWrite(values, results) {
  const at = columns(values[0]);
  const by = {};
  results.forEach(function (r) { by[typedKey(r.typed[0], r.typed[1])] = r; });
  return values.slice(1).map(function (row) {
    const r = by[typedKey(row[at.artist], row[at.song])];
    if (!r || !String(row[at.artist]).trim()) return null;
    return { code: r.code, state: STATE[r.state] || r.state, perDay: r.a_day === null ? '-' : r.a_day, since: r.since };
  });
}

/* ---------------- Google and GitHub ---------------- */

function onOpen() {
  SpreadsheetApp.getUi().createMenu('Musicallibration')
    .addItem('Kirim sekarang / Send now', 'sendNow')
    .addItem('Ambil hasil / Get results', 'getResults')
    .addSeparator()
    .addItem('Pasang timer / Set the timer', 'setup')
    .addToUi();
}

/** Run once. Makes the tab if needed, starts a first run to prove the token works, and sets the three daily timers. Safe to run again. */
function setup() {
  start(false);      // stops here with a clear message when the token is wrong. Only reading would work with any token
  ScriptApp.getProjectTriggers().forEach(function (t) { ScriptApp.deleteTrigger(t); });
  // Google starts these within 15 minutes of the time given.
  timer('morning', 7, 45);        // the job waits for the new file, and makes the list by about 08:50 at the latest
  timer('secondTry', 8, 20);      // GitHub sometimes leaves a run waiting in its queue
  timer('getResults', 9, 30);
  timer('morning', 10, 45);       // the data file sometimes comes online as late as 10:16
  tell('Timer terpasang. Daftar dibuat tiap pagi sekitar 07.45 WIB. / The timer is set for about 07:45 WIB every morning.');
}

function timer(name, hour, minute) {
  ScriptApp.newTrigger(name).timeBased().everyDays(1).atHour(hour).nearMinute(minute).inTimezone(ZONE).create();
}

function morning() {
  start(true);
}

/** Asks again when today's list is not out yet. If the first run is busy after all, this one stops within a minute. */
function secondTry() {
  const r = UrlFetchApp.fetch(DATA + 'today.json', { muteHttpExceptions: true });
  const today = Utilities.formatDate(new Date(), ZONE, 'yyyy-MM-dd');
  if (r.getResponseCode() !== 200 || JSON.parse(r.getContentText()).date !== today) start(true);
}

function sendNow() {
  const n = start(false);
  tell(n + ' temuan terkirim. Hasilnya siap sekitar 10 menit lagi. / ' + n + ' finds sent. Results in about 10 minutes.');
}

/** Starts the job with the finds. Returns how many were sent. */
function start(isMorning) {
  const finds = toSend(prepareTab().getDataRange().getValues());
  github('/dispatches', { ref: 'main', inputs: { finds: JSON.stringify(finds), morning: isMorning ? 'true' : '' } });
  return finds.length;
}

function getResults() {
  const r = UrlFetchApp.fetch(DATA + 'sheet.json', { muteHttpExceptions: true });
  if (r.getResponseCode() === 404) return tell('Belum ada hasil. / No results yet.');
  if (r.getResponseCode() !== 200) throw new Error('GitHub HTTP ' + r.getResponseCode());
  const lock = LockService.getDocumentLock();
  lock.waitLock(20000);
  try {
    const sheet = prepareTab();
    const values = sheet.getDataRange().getValues();
    const at = columns(values[0]);
    const data = JSON.parse(r.getContentText());
    const found = toWrite(values, data.rows);
    found.forEach(function (x, i) {
      if (!x) return;
      ['code', 'state', 'perDay', 'since'].forEach(function (k) { sheet.getRange(i + 2, at[k] + 1).setValue(x[k]); });
    });
    const n = found.filter(Boolean).length, all = toSend(values).length;
    const when = Utilities.formatDate(new Date(data.made), ZONE, 'dd-MM HH:mm');
    tell(n + ' dari ' + all + ' temuan sudah ada hasilnya (data ' + when + ' WIB). / ' + n + ' of ' + all + ' finds have results (data from ' + when + ' WIB).');
  } finally {
    lock.releaseLock();
  }
}

function prepareTab() {
  const book = SpreadsheetApp.getActiveSpreadsheet();
  const sheet = book.getSheetByName(TAB) || book.insertSheet(TAB, 0);
  const width = Math.max(sheet.getLastColumn(), 1);
  const at = columns(sheet.getRange(1, 1, 1, width).getValues()[0]);
  const missing = Object.keys(COL).filter(function (k) { return !(k in at); }).map(function (k) { return COL[k]; });
  if (missing.length) {
    sheet.getRange(1, sheet.getLastColumn() + 1, 1, missing.length).setValues([missing]).setFontWeight('bold');
    sheet.setFrozenRows(1);
  }
  return sheet;
}

function github(path, body) {
  const token = PropertiesService.getScriptProperties().getProperty('GITHUB_TOKEN');
  if (!token) throw new Error('Isi GITHUB_TOKEN di Project Settings > Script Properties. / Add GITHUB_TOKEN in Project Settings > Script Properties.');
  const options = {
    method: 'post',
    headers: { Authorization: 'Bearer ' + token.trim(), Accept: 'application/vnd.github+json' },
    contentType: 'application/json',
    payload: JSON.stringify(body),
    muteHttpExceptions: true,
  };
  const r = UrlFetchApp.fetch('https://api.github.com/repos/' + REPO + '/actions/workflows/' + WORKFLOW + path, options);
  const code = r.getResponseCode();
  if (code >= 200 && code < 300) return;
  // An error stops the run, and Google emails you about a timer that failed.
  if (code === 401) throw new Error('Token GitHub salah atau kedaluwarsa. Buat yang baru. / The GitHub token is wrong or has expired. Make a new one.');
  if (code === 403 || code === 404) throw new Error('Token GitHub butuh izin "Actions: Read and write" untuk ' + REPO + '. / The GitHub token needs "Actions: Read and write" for ' + REPO + '.');
  throw new Error('GitHub HTTP ' + code + ': ' + r.getContentText().slice(0, 200));
}

/** Shows a message in the sheet. A timer has no screen, so it goes to the log there. */
function tell(message) {
  try {
    SpreadsheetApp.getActiveSpreadsheet().toast(message, 'Musicallibration', 10);
  } catch (e) {
    console.log(message);
  }
}

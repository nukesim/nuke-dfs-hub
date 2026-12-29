// Run: node --test tests/test_pga_bestball_model.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'assets/pga_bestball_2027.html'), 'utf8');
const source = html.match(/<script>([\s\S]*)<\/script>/)[1]
  .replace('applyMarket();normalizeSmart();renderHistoryStatus();settings();render();initCloud();', '');

function model() {
  const elements = new Map();
  const element = () => ({ value: '', checked: false, style: {}, dataset: {},
    classList: { add() {}, remove() {}, contains() { return false; }, toggle() {} },
    addEventListener() {}, querySelectorAll() { return []; }, appendChild() {},
    setAttribute() {}, remove() {}, showModal() {}, close() {} });
  const document = { getElementById(id) {
    if (!elements.has(id)) elements.set(id, element());
    return elements.get(id);
  }, querySelectorAll() { return []; }, addEventListener() {}, createElement: element };
  const ctx = vm.createContext({ document, window: { addEventListener() {}, location: {} },
    localStorage: { getItem() { return null; }, setItem() {}, removeItem() {} },
    setInterval() {}, setTimeout() {}, clearTimeout() {}, URL, Blob, console,
    fetch() { throw Error('Model must work without network access'); } });
  vm.runInContext(source, ctx);
  const run = code => vm.runInContext(code, ctx);
  run('applyMarket(); normalizeSmart();');
  return run;
}

test('the offline factual snapshot matches the refresh output and covers the ADP pool', () => {
  const run = model();
  assert.deepEqual(JSON.parse(run('JSON.stringify(research2027)')),
    JSON.parse(fs.readFileSync(path.join(root, 'data/pga_bestball_research_2027.json'))));
  assert.equal(run('players.filter(p=>p.a!==null).length'), 127);
  assert.equal(run('players.filter(p=>p.a!==null&&research2027.profiles[p.id]).length'), 124);
  assert.equal(run('active().length'), 25);
  assert.equal(run('players.filter(p=>p.a!==null&&Object.keys(historyRecords(p)).length).length'), 125);
});

test('Parry retains full status and Players eligibility without automatic Signature or major entry', () => {
  const run = model();
  run("var p=players.find(p=>p.n==='John Parry'), e=id=>events.find(e=>e.id===id)");
  assert.equal(run('auditFull(p)'), true);
  assert.equal(run("latestQualified(p,e('players'))"), true);
  assert.ok(run("prob(p,e('players'))") >= .90);
  assert.equal(run("latestQualified(p,e('masters'))"), false);
  assert.ok(run("prob(p,e('masters'))") < .04);
  assert.ok(run("events.filter(e=>e.type==='Signature').every(e=>prob(p,e)<.06)"));
});

test('past major starts and old forecasts cannot bypass current qualification', () => {
  const run = model();
  run("var p=players.find(p=>p.n==='Jackson Koivun'), e=events.find(e=>e.id==='travelers')");
  run("latestSchedule[p.id]={...latestSchedule[p.id],travelers:{p:99,status:'Forecast'}}; historyById.set(p.id,{2026:{year:2026,available:new Set([e.id]),played:new Set([e.id]),source:'test'}})");
  assert.equal(run('latestQualified(p,e)'), false);
  assert.ok(run('prob(p,e)') <= run('entryChance(p,e)'));
  assert.ok(run('prob(p,e)') < .3);
  // A deliberately entered user override still takes precedence.
  run("setOverride(p,e,91,'My schedule research')");
  assert.equal(run('prob(p,e)'), .91);
});

test('early Signature qualification is limited to the first two events', () => {
  const run = model();
  run("var p=players.find(p=>p.n==='Ben Kohles'), e=id=>events.find(e=>e.id===id)");
  assert.equal(run("latestQualified(p,e('pebble'))"), true);
  assert.equal(run("latestQualified(p,e('genesis'))"), true);
  assert.equal(run("latestQualified(p,e('cadillac'))"), false);
  assert.equal(run("regularContext(p).transition"), true);
});

test('official winner and conditional categories override stale rank-based status', () => {
  const run = model();
  run("var p=players.find(p=>p.n==='Austin Eckroat'); p.r=null");
  assert.equal(run('auditFull(p)'), true);
  assert.ok(run("prob(p,events.find(e=>e.id==='sentry'))") > .70);
  run("p=players.find(p=>p.n==='Jason Day')");
  assert.equal(run('officialStatus(p).kind'), '101-110');
  assert.equal(run('auditFull(p)'), false);
});

test('injury absences and reduced Signature access are distinguished from voluntary skips', () => {
  const run = model();
  run("var p=players.find(p=>p.n==='Sungjae Im'), e=events.find(e=>e.id==='am')");
  assert.equal(run('absenceWeight(p,e,2026)'), 0);
  assert.equal(run('absenceWeight(p,e,2025)'), 1);
  run("p=players.find(p=>p.n==='Corey Conners')");
  assert.equal(run('regularContext(p).changed'), true);
  assert.equal(run('absenceWeight(p,e,2026)'), .25);
});

test('all draftable probabilities are finite and mutually exclusive same-week starts sum to at most one', () => {
  const run = model();
  assert.equal(run(`players.filter(p=>p.a!==null).every(p=>events.every(e=>{
    const v=prob(p,e);return Number.isFinite(v)&&v>=0&&v<=1;
  }))`), true);
  assert.equal(run(`players.filter(p=>p.a!==null).every(p=>[...new Set(events.map(e=>e.date))].every(date=>
    events.filter(e=>e.date===date).reduce((s,e)=>s+prob(p,e),0)<=1+1e-9))`), true);
});

test('official and saved historical records remain available when no live archive is injected', () => {
  const run = model();
  assert.equal(run('HIST_ARCHIVES.seasons.length'), 0);
  run("var p=players.find(p=>p.n==='John Parry')");
  assert.equal(run('historyRecords(p)[2026].kind'), 'official PGA Tour results');
  assert.equal(run("historyRecords(p)[2026].played.has('open')"), true);
  assert.equal(run("historyFlag(p,events.find(e=>e.id==='open'),2026)"), 1);
  assert.equal(run("historyRecords(p)[2026].played.has('deere')"), false);
  run("p=players.find(p=>p.n==='Will Zalatoris')");
  assert.equal(run('events.every(e=>prob(p,e)===0)'), true);
});

test('positive official starts remain visible when a secondary calendar omits the event', () => {
  const run = model();
  assert.equal(run(`players.filter(p=>research2027.profiles[p.id]?.played.length).every(p=>{
    const h=historyRecords(p)[2026]; return [...h.played].every(id=>h.available.has(id));
  })`), true);
});

test('the starts dialog renders sources, qualification uncertainty and comparable counts', () => {
  const run = model();
  run("showStarts(players.find(p=>p.n==='John Parry').id); renderHistoryStatus()");
  assert.match(run("$('startsCards').innerHTML"), /Still needs qualification/);
  assert.match(run("$('startsRows').innerHTML"), /Not yet qualified/);
  assert.match(run("$('startsRows').innerHTML"), /2027 eligibility verified/);
  assert.match(run("$('startsNotes').innerHTML"), /Official qualifiers/);
  assert.match(run("$('historyStatus').textContent"), /124\/127 official 2026/);
});

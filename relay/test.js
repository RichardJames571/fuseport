// Tests of the relay: node test.js runs them on server.js; WRANGLER=<path of wrangler/bin/wrangler.js>
// also on worker.js, in Cloudflare's own runtime on this computer. Nothing leaves it. PORT=<n>: they listen from there on.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdtempSync, readdirSync, rmSync } from 'node:fs';
import { connect } from 'node:net';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';
import * as core from './core.js';

const file = n => fileURLToPath(new URL(n, import.meta.url));
const sleep = ms => new Promise(r => setTimeout(r, ms));
let ports = +process.env.PORT || 0;
const port = other => ports ? ports++ : other;
const hex = b => Buffer.from(b).toString('hex');

class Player {
  all = [];
  waiting = [];
  constructor(url, headers) {
    this.ws = new WebSocket(url, headers && { headers });
    this.ws.binaryType = 'arraybuffer';
    this.ws.onmessage = e => { this.all.push(typeof e.data === 'string' ? e.data : new Uint8Array(e.data)); this.ring(); };
    this.opened = new Promise((ok, no) => { this.ws.onopen = ok; this.ws.onerror = () => no(new Error('refused')); });
    this.closed = new Promise(ok => { this.ws.onclose = e => { this.code = e.code; ok(e.code); this.ring(); }; });
  }
  ring() { this.waiting.splice(0).forEach(f => f()); }
  async next(ms = 3000) {
    const until = Date.now() + ms;
    while (!this.all.length) {
      if (Date.now() >= until || this.code) throw new Error('nothing came');
      await Promise.race([new Promise(r => this.waiting.push(r)), sleep(until - Date.now())]);
    }
    const [, room, n] = /^(room \S+) (\d+)$/.exec(this.all[0]) || [];
    if (!room) return this.all.shift();
    assert.equal(+n, this.hellos), this.all.shift();  // (which hello it is for)
    return room;
  }
  async silent(ms = 200) { await sleep(ms); assert.equal(this.all.length, 0, 'something came'); }
  hellos = 0;
  send(d) { this.ws.send(d); if (/^hello /.test(d)) this.hellos++; }
}
const HOLD = 2000;
const SEEK = 'hello seek 1';
const record = (to, body) => Uint8Array.from([9, to, body.length & 255, body.length >> 8, ...body]);

async function suite(name, base, extra = {}) {
  const from = extra.from || 'CF-Connecting-IP';
  const ws = base.replace('http', 'ws');
  let house = 1;
  const at = path => new Player(ws + path, { [from]: `10.0.${house >> 8}.${house++ & 255}` });
  const lobby = async (game, hello = 'hello host 1') => { const p = at('/1/lobby/' + game); await p.opened; p.send(hello); return p; };
  const status = async (path, options = {}) => (await fetch(base + path, options)).status;
  const pair = async game => {
    const a = await lobby(game), b = await lobby(game, SEEK), r = await a.next();
    assert.equal(r, await b.next());
    assert.match(r, /^room [0-9a-f]{64}$/);
    a.ws.close(), b.ws.close();
    const id = r.slice(5);
    if (!extra.ids) extra.ids = [];
    extra.ids.push(id);
    const x = at('/1/room/' + id);
    await x.opened;
    const you = await x.next(), y = at('/1/room/' + id);
    await y.opened;
    const you2 = await y.next();
    assert.match(you, /^you 0 [0-9a-f]{12}$/), assert.match(you2, /^you 1 [0-9a-f]{12}$/);
    assert.equal(await y.next(), 'in ' + you.slice(4)), assert.equal(await x.next(), 'in ' + you2.slice(4));
    assert.equal(parseInt(you.slice(6, 8), 16) & 3, 2);
    return [x, y, id];
  };
  const test = async (what, f) => { await f(); console.log(`  ${name}: ${what}`); };

  await test('only the same game meets, first come first', async () => {
    const eur = await lobby('eur-1'), a = await lobby('usa-1');
    await a.silent();
    const a2 = await lobby('usa-1');
    await a2.silent();
    const b = await lobby('usa-1', SEEK), c = await lobby('usa-1', SEEK);
    assert.equal(await a.next(), await b.next());
    assert.equal(await a2.next(), await c.next());
    await eur.silent();
    for (const p of [a, a2, b, c, eur]) p.ws.close();
  });
  await test('a word only finds the same word', async () => {
    const a = await lobby('w-1', 'hello host 1 676f6b75'), b = await lobby('w-1'), c = await lobby('w-1', 'hello host 1 7667');
    await a.silent(), await b.silent();
    const d = await lobby('w-1', 'hello seek 1 676f6b75');
    assert.equal(await a.next(), await d.next());
    await b.silent(), await c.silent();
    for (const p of [a, b, c, d]) p.ws.close();
  });
  await test('only a host and a seeker of the same kind meet', async () => {
    const all = [];
    const come = async hello => (all.push(await lobby('k-1', hello)), all.at(-1));
    const trade = await come('hello host 10a'), fight = await come('hello host 10b'), fight2 = await come('hello host 10b');
    const seek = await come('hello seek 10b'), other = await come('hello seek 10c'), other2 = await come('hello seek 10c');
    assert.equal(await fight.next(), await seek.next());
    for (const p of [trade, fight2, other, other2]) await p.silent(50);
    const seek2 = await come('hello seek 10a');
    assert.equal(await trade.next(), await seek2.next());
    for (const p of [fight2, other, other2]) await p.silent(50);
    // on the line that is open: from a seeker to a host, to nothing, to another kind
    other.send('hello host 10c');
    assert.equal(await other.next(), await other2.next());
    fight2.send('hello none');
    const late = await come('hello seek 10b');
    await late.silent(), await fight2.silent(50);
    late.send('hello seek 10d'), fight2.send('hello host 10d');
    assert.equal(await late.next(), await fight2.next());
    all.forEach(p => p.ws.close());
  });
  await test('nobody holds others up: one host, two who look', async () => {
    const h = await lobby('p-1'), s = await lobby('p-1', SEEK), t = await lobby('p-1', SEEK);
    assert.equal(await h.next(), await s.next());
    const began = Date.now();
    assert.equal(await s.next(HOLD + 3000), 'part');
    assert.ok(Date.now() - began > HOLD - 200);
    await t.silent(50), await h.silent(50);
    s.send(SEEK), await sleep(50), h.send('hello host 1');
    assert.equal(await h.next(), await t.next());   // (not the same one again)
    await s.silent(50);
    // those who play stay together, however long somebody waits
    h.send('hello play'), t.send('hello play');
    await sleep(HOLD * 2.5);
    for (const p of [h, s, t]) await p.silent(10);
    // over: the one who waited comes first
    h.send('hello host 1'), t.send(SEEK);
    assert.equal(await h.next(), await s.next());
    await t.silent(50);
    for (const p of [h, s, t]) p.ws.close();
  });
  await test('nobody holds others up: two hosts, one who looks and does not leave when asked', async () => {
    const h = await lobby('p-2'), s = await lobby('p-2', SEEK);
    assert.equal(await h.next(), await s.next());
    await sleep(HOLD + 300), await s.silent(10);    // (nobody waits: nobody is asked)
    const i = await lobby('p-2');
    assert.equal(await s.next(), 'part');
    assert.equal(await h.next(core.PART_MS + 3000), 'part');
    h.send('hello none'), await i.silent();
    s.send(SEEK);
    assert.equal(await s.next(), await i.next());
    for (const p of [h, i, s]) p.ws.close();
  });
  await test('nobody holds others up: one who only says that it plays, or is gone', async () => {
    const h = await lobby('p-3'), liar = await lobby('p-3', SEEK), t = await lobby('p-3', SEEK);
    assert.equal(await h.next(), await liar.next());
    liar.send('hello play');
    assert.equal(await liar.next(HOLD + 3000), 'part');
    liar.send('hello play'), await sleep(core.PART_MS / 2), liar.send('hello play');  // (saying it again is no way out)
    assert.equal(await h.next(core.PART_MS + 3000), 'part');
    h.send('hello host 1');
    assert.equal(await h.next(), await t.next());
    // the seeker's line ends, but it stays in the relay's room: the host is not lost
    const u = await lobby('p-3', SEEK);
    t.ws.close();
    u.send(SEEK);
    assert.equal(await h.next(HOLD + core.PART_MS + 3000), 'part');
    h.send('hello host 1');
    assert.equal(await h.next(), await u.next());
    // both play, and one's line breaks: the other one is left in peace
    h.send('hello play'), u.send('hello play'), await sleep(100), u.ws.close();
    const v = await lobby('p-3', SEEK);
    await sleep(HOLD + core.PART_MS + 1000), await h.silent(10);
    for (const p of [h, liar, v]) p.ws.close();
  });
  await test('an odd hello is refused', async () => {
    for (const bad of ['hello', 'hello 676f', 'hello host', 'hello seek 1 z', 'hello host 1 6', 'hello Host 1', 'hello host 11111111111111111', 'hello play 1',
      'hello none ', ' hello none', 'hello host 1 ' + '61'.repeat(97), 'part', '', new Uint8Array(5), 'x'.repeat(5000)]) {
      const p = await lobby('b-1', bad);
      assert.equal(await p.closed, 1002, String(bad));
    }
    const p = await lobby('b-1');
    for (let i = 0; i < core.HELLOS_BURST + 5; i++) p.send(i & 1 ? 'hello none' : SEEK);
    assert.equal(await p.closed, 1008);
  });
  await test('somebody who left the lobby is not found', async () => {
    const a = await lobby('l-1');
    a.ws.close();
    await a.closed;
    await sleep(100);
    const b = await lobby('l-1');
    await b.silent();
    b.ws.close();
  });
  await test('messages: order, sizes, to all, to one, "from" cannot be faked', async () => {
    const [x, y] = await pair('m-1');
    for (let i = 0; i < 100; i++) x.send(record(i & 1 ? 255 : 1, [i, 7]));
    for (let i = 0; i < 100; i++) assert.deepEqual([...await y.next()], [0, i & 1 ? 255 : 1, 2, 0, i, 7]);
    for (const n of [0, 1, 1478, core.BODY_MOST]) {
      const body = crypto.getRandomValues(new Uint8Array(n));
      y.send(record(255, body));
      assert.equal(hex((await x.next()).slice(4)), hex(body));
    }
    const two = new Uint8Array([...record(1, [1]), ...record(77, [2]), ...record(255, [3])]);
    x.send(two);  // (77: nobody)
    assert.deepEqual([...await y.next()], [0, 1, 1, 0, 1]);
    assert.deepEqual([...await y.next()], [0, 255, 1, 0, 3]);
    await x.silent();
    x.send('ping');
    assert.equal(await x.next(), 'pong');
    y.ws.close();
    assert.equal(await x.next(), 'out 1');
    x.ws.close();
  });
  await test('a room is for two', async () => {
    const [x, y, id] = await pair('r-1');
    await assert.rejects(at('/1/room/' + id).opened);
    x.ws.close(), y.ws.close();
  });
  await test('nonsense ends only the one who says it', async () => {
    for (const bad of [new Uint8Array([0, 255, 9, 0, 1]), new Uint8Array(3), record(255, new Uint8Array(core.BODY_MOST + 1)), 'text', new Uint8Array(core.FRAME_MOST + 1)]) {
      const [x, y] = await pair('n-1');
      x.send(bad);
      assert.equal(await y.next(), 'out 0');
      assert.ok([1002, 1009].includes(await x.closed));
      y.ws.close();
    }
      });
  await test('a flood ends', async () => {
    const [x, y] = await pair('f-1');
    for (let i = 0; i < 2000; i++) x.send(record(255, [1]));
    assert.equal(await x.closed, 1008);
    let n = 0;
    while (typeof await y.next() !== 'string') n++;
    assert.ok(n >= core.FRAMES_BURST && n < core.FRAMES_BURST + 200, String(n));
    y.ws.close();
  });
  await test('versions, names and limits', async () => {
    assert.equal(await status('/'), 200);
    assert.equal(await status('/2/lobby/a'), 410);
    assert.equal(await status('/1/lobby/a'), 426);
    assert.equal(await status('/1/lobby/a%20b'), 400);
    assert.equal(await status('/1/room/12'), 400);
    assert.equal(await status('/1/room/' + 'a'.repeat(32)), 400);
    assert.equal(await status('/x'), 404);
    assert.equal(await status('/1/pass/a'), 405);
    const same = [];
    for (let i = 0; i <= core.LOBBY_PER_GROUP; i++) same.push(new Player(ws + '/1/lobby/t-1', { [from]: '10.9.9.9' }));
    const r = await Promise.allSettled(same.map(p => p.opened));
    assert.equal(r.filter(v => v.status === 'rejected').length, 1);
    same.forEach(p => p.ws.close());
  });
  await test('StreetPass messages', async () => {
    const secret = n => new Uint8Array(16).fill(n);
    const post = async (what, who, had = [], body = []) => {
      const d = new Uint8Array([what, ...secret(who), had.length, ...had.flat(), ...body]);
      const r = await fetch(base + '/1/pass/p-1', { method: 'POST', body: d, headers: { [from]: '10.8.0.' + who } });
      if (r.status !== 200) return r.status;
      const a = new Uint8Array(await r.arrayBuffer()), out = [];
      for (let p = 1; p < a.length;) {
        const n = a[p + 8] | (a[p + 9] << 8);
        out.push({ mark: [...a.slice(p, p + 8)], body: [...a.slice(p + 10, p + 10 + n)] }), p += 10 + n;
      }
      assert.equal(out.length, a[0]);
      return out;
    };
    assert.deepEqual(await post(1, 1, [], [1, 1]), []);  // (not the own one)
    const [one] = await post(1, 2, [], [2, 2]);
    assert.deepEqual(one.body, [1, 1]);
    assert.deepEqual(await post(1, 2, [one.mark]), []);  // (had, and nothing new to leave)
    await post(1, 1, [], [1, 9]);                        // a new one takes the place of the old one
    const again = await post(1, 2, [one.mark]);
    assert.deepEqual(again.map(p => p.body), [[1, 9]]);
    for (let i = 3; i < 12; i++) await post(1, i, [], Array(core.PASS_MOST).fill(i));
    const five = await post(1, 1);
    assert.equal(five.length, core.PASS_GIVEN);
    const rest = await post(1, 1, five.map(p => p.mark));
    assert.equal(rest.length, 5);
    assert.equal(new Set([...five, ...rest].map(p => p.body[0])).size, 10);
    assert.deepEqual(await post(2, 2), []);
    const left = await post(1, 1, [...five, ...rest].filter(p => p.body[0] !== 2).map(p => p.mark));
    assert.deepEqual(left, []);                          // (2 is gone)
    assert.equal(await post(1, 1, [], Array(core.PASS_MOST + 1).fill(0)), 400);
    assert.equal(await post(3, 1), 400);
    const big = await fetch(base + '/1/pass/p-1', { method: 'POST', body: new Uint8Array(9000) }).then(r => r.status, () => 413);
    assert.equal(big, 413);
  });
  const refused = async p => assert.equal(await p.opened.then(() => 'open', () => 'refused'), 'refused');
  await test('a room only with an id the lobby gave out, and once', async () => {
    const [x, y, id] = await pair('i-1');
    await refused(at('/1/room/' + 'ab'.repeat(32)));
    await refused(at('/1/room/' + id.slice(0, -1) + (id.at(-1) === '0' ? '1' : '0')));
    x.ws.close(), y.ws.close();
    await x.closed, await y.closed, await sleep(300);
    await refused(at('/1/room/' + id));
  });
  await test('one address opens only a few rooms, others go on', async () => {
    const mine = () => { const p = new Player(ws + '/1/lobby/o-1', { [from]: '10.7.7.7' }); return p.opened.then(() => (p.send('hello host 1'), p)); };
    const held = [];
    for (let i = 0; i < core.ROOMS_PER_GROUP; i++) {
      const a = await mine(), b = await lobby('o-1', SEEK);
      assert.match(await a.next(), /^room /), assert.match(await b.next(), /^room /);
      held.push(a, b);
    }
    const a = await mine(), b = await lobby('o-1', SEEK);
    assert.equal(await a.next(), 'no 429');
    await b.silent();
    const c = await lobby('o-1');
    assert.equal(await b.next(), await c.next());  // (who was not at fault is found by the next one)
  });
  await test('who sends too much for long is put out', async () => {
    const [x, y] = await pair('f-1');
    for (let i = 0; i <= core.FRAMES_BURST + 40; i++) x.send(record(255, [1]));
    assert.equal(await Promise.race([x.closed, sleep(3000)]), 1008);
    y.ws.close();
  });
  if (extra.more) await extra.more(test, { at, lobby, pair });
}

// ---- parts without a server
{
  process.removeAllListeners('warning');
  const { DatabaseSync } = await import('node:sqlite');
  const db = new DatabaseSync(':memory:');
  const exec = (sql, ...v) => /^SELECT|RETURNING/.test(sql) ? db.prepare(sql).all(...v) : (db.prepare(sql).run(...v), []);
  const p = new core.Passes(exec), day = 86400000, d = n => new Uint8Array([1, ...Array(16).fill(n), 0, n]);
  await p.post(d(1), 1, 0);
  assert.equal((await p.post(d(2), 1, 59 * day)).body[0], 1);
  assert.equal((await p.post(d(3), 1, 61 * day)).body[0], 1);
  assert.equal(exec('SELECT * FROM pass').length, 2);  // (the first is deleted, not only hidden)
  assert.ok(!exec('SELECT who FROM pass').some(r => r.who.includes('02020202')));
  for (let i = 10; i < 10 + core.PASS_NEW_PER_GROUP; i++) assert.equal((await p.post(d(i), 7, 61 * day)).status, 200);
  assert.equal((await p.post(d(99), 7, 61 * day)).status, 429);            // (a made-up player too many)
  assert.equal((await p.post(d(10), 7, 61 * day)).status, 200);            // (a known one)
  assert.equal((await p.post(d(98), 8, 61 * day)).status, 200);            // (another address)
  assert.equal((await p.post(d(99), 7, 62 * day)).status, 200);            // (tomorrow)
  assert.equal(p.came(-3).fresh, exec('SELECT * FROM pass').length);
  exec('UPDATE came SET posts = ? WHERE grp = -1', core.PASS_A_DAY);
  assert.equal((await p.post(d(98), 8, 62 * day)).status, 509);
  assert.equal((await p.post(d(98), 8, 63 * day)).status, 200);

  const t = 100 * day, make = o => new core.Day(((b = new DatabaseSync(':memory:')) =>
    (sql, ...v) => /^SELECT/.test(sql) ? b.prepare(sql).all(...v) : (b.prepare(sql).run(...v), []))(), o);
  const y = make(), key = y.key(), { room } = await y.open([1, 2], t);
  assert.equal(key, y.key());
  assert.ok(await core.goodRoom(key, room, t + 59000));
  assert.ok(!await core.goodRoom(key, room, t + 61000) && !await core.goodRoom(core.newKey(), room, t));
  assert.ok(y.begin(room, t + 1000) && !y.begin('a'.repeat(64), t));
  const ran = (sent, seconds) => ({ sent, seconds });
  assert.equal(y.report(room, ran(2000, 250), false, t + core.REPORT_MS), 0);
  assert.equal(y.report(room, ran(3000, 400), true, t + 2 * core.REPORT_MS), 0);
  assert.ok(!y.begin(room, t + 2 * core.REPORT_MS) && y.report(room, ran(1, 0), false, t));
  assert.deepEqual({ ...y.used(-1) }, { requests: 6 + 150 + 4, seconds: 400, rooms: 1 });
  // a full day: no new rooms, the running ones go on until the last part of it; a new day at 0:00
  const last = (await y.open([1, 2], t)).room;
  y.begin(last, t), y.add(-1, core.DAY_REQUESTS_NEW);
  assert.equal(y.ask(5, t), 509), assert.equal((await y.open([5, 6], t)).no, 509);
  assert.equal(y.report(last, ran(1, 0), false, t), 0);
  y.add(-1, core.DAY_REQUESTS_ALL - core.DAY_REQUESTS_NEW);
  assert.equal(y.report(last, ran(2, 0), false, t), 509);
  assert.equal(y.ask(5, t + day), undefined);
  // one address does not get all of it
  y.add(9, core.DAY_PER_GROUP + 1);
  assert.equal(y.ask(9, t + day), 429);
  const long = (await y.open([10, 11], t + day)).room;
  y.begin(long, t + day), y.add(10, 0, core.HOURS_PER_GROUP * 3600 + 1);
  assert.equal(y.ask(10, t + day), 429), assert.equal(y.report(long, ran(1, 0), false, t + day), 0);
  y.add(10, 0, core.HOURS_PER_GROUP * 1200);
  assert.equal(y.report(long, ran(2, 0), false, t + day), 429);
  const home = make({ free: false });
  home.add(-1, 1e9);
  assert.equal(home.ask(1, t), undefined);
  assert.equal(core.household('2001:db8::1'), core.household('2001:DB8:0:0:9::2'));
  assert.notEqual(core.household('2001:db8:1::1'), core.household('2001:db8::1'));
  const g = new core.Gate();
  for (let i = 0; i < core.TRIES_A_MINUTE; i++) assert.ok(g.allows('1.2.3.4', 1000));
  assert.ok(!g.allows('1.2.3.4', 1000) && g.allows('1.2.3.5', 1000) && g.allows('1.2.3.4', 70000));
  for (const n of core.GAMES) assert.ok(core.games('')(n));
  assert.ok(!core.games('')(core.PASS_ONLY, 'lobby') && core.games('')(core.PASS_ONLY, 'pass') && core.games('')(core.GAMES[0], 'lobby'));
  assert.ok(!core.games('')('junk') && core.games('*')('junk') && core.games('a, b')('b') && !core.games('a, b')(core.GAMES[0]));
  // a player who changes their mind, or leaves, while the room is asked for: the other one is not lost
  const fake = () => ({ state: {}, up: true, got: [], same(o) { return this === o; }, open() { return this.up; }, seen: () => Date.now(),
    send(d) { this.got.push(d); }, close() { this.up = false; } });
  let l;
  for (const change of [s => s.close(), s => l.message(s, 'hello none'), s => l.message(s, 'hello host 2')]) {
    for (const who of [0, 1]) {
      const p = [fake(), fake(), fake()];
      let answer;
      l = new core.Lobby(() => p.filter(s => s.state.id && s.up), () => new Promise(ok => answer = ok), () => {});
      p.forEach((s, i) => l.enter(s, i));
      await l.message(p[0], 'hello host 1');
      const asked = l.message(p[1], 'hello seek 1');
      await change(p[who]);
      answer({ room: 'x' }), await asked;
      assert.deepEqual(p.map(s => s.got.length), [0, 0, 0]);
      assert.ok(p[1 - who].state.waits);
      const third = l.message(p[2], who ? 'hello seek 1' : 'hello host 1');
      answer({ room: 'y' }), await third;
      assert.deepEqual([p[1 - who].got, p[2].got], [['room y 1'], ['room y 1']]);
      assert.equal(p[who].got.length, 0);
    }
  }
  console.log('  core: messages expire, addresses and the day are counted');

  // A whole day with rooms and the account of them, on a made-up clock: from `groups` addresses somebody keeps as many
  // rooms open as they get, with a message every so many ms (0: only the "ping"s that keep the line). Two honest players
  // are in the game's room together for four hours, slowly: only signs of life, one a second from each
  const wholeDay = async (groups, every) => {
    const real = Date.now, t0 = 1000 * day;
    let now = t0;
    Date.now = () => now;
    try {
      const y = make(), out = { refused: null, ended: null, honest: 0 }, held = [];
      const enter = async g => {
        if (y.ask(g, now) || y.ask(g, now)) return;
        const { room } = await y.open([g, g + (g > 4000)], now);
        if (!room || !y.begin(room, now)) return;
        const all = [], r = { id: room, g, all, next: now, core: new core.Room(() => all) };
        for (let i = 0; i < 2; i++) {
          const s = { state: {}, on: true, send() {}, close() { s.on = false; }, open: () => s.on, seen: () => now, same: o => o === s };
          all.push(s), r.core.enter(s);
        }
        return r;
      };
      const sign = new Uint8Array([0, 255, 1, 0, 1]);
      let honest = await enter(4001);
      for (let min = 5; min < 24 * 60; min += 5) {
        for (const r of honest && min <= 240 ? [...held, honest] : held) {
          const each = r === honest ? 500 : every;
          for (let k = 0; each && r.next < t0 + min * 60000; r.next += each) now = r.next, r.core.message(r.all[k++ & 1], sign.slice());
        }
        now = t0 + min * 60000;
        const goes = r => {
          const left = r.core.sweep(), no = y.report(r.id, r.core.carried(), !left, now);
          if (no) y.report(r.id, r.core.carried(), true, now);
          if (no === 509) out.ended ??= min / 60;
          return left && !no;
        };
        if (honest && min <= 240) assert.ok(goes(honest), `two slow players are put out after ${min} minutes`), out.honest = min;
        else if (honest) y.report(honest.id, honest.core.carried(), true, now), honest = null;
        held.splice(0, held.length, ...held.filter(goes));
        for (let g = 1; g <= groups; g++)
          while (held.filter(r => r.g === g).length < core.ROOMS_PER_GROUP) {
            const r = await enter(g);
            if (!r) break;
            held.push(r);
          }
        if (y.ask(4005, now) === 509) out.refused ??= min / 60;
      }
      return { ...out, ...y.used(-1), slow: y.used(4001).seconds };
    } finally { Date.now = real; }
  };
  // one address that keeps the lobbies awake is stopped after its own share, and the day goes on for the others
  {
    const real = Date.now, t0 = 1000 * day;
    let now = t0;
    Date.now = () => now;
    try {
      const y = make(), line = () => {
        const s = { state: {}, on: true, send() {}, close() { s.on = false; }, open: () => s.on, seen: () => now, same: o => o === s };
        const l = new core.Lobby(() => [s], () => ({ no: 503 }), () => {}, undefined, (g, n) => y.lobby(g, n, now));
        l.enter(s, 7);
        return { s, l };
      };
      let lines = [], stopped;
      for (; now < t0 + day - 60000; now += 10000) {
        if (!(lines = lines.filter(x => x.s.on)).length) {
          if (y.ask(7, now)) stopped ??= (now - t0) / 3600000;
          else lines = [line(), line()];
        }
        for (const x of lines) await x.l.message(x.s, 'hello none');
      }
      assert.ok(stopped > 0.5 && stopped <= core.HOURS_PER_GROUP, String(stopped));
      assert.ok(y.used(-1).seconds < 3600 * (core.HOURS_PER_GROUP * 4 / 3 + 0.2), String(y.used(-1).seconds));
      assert.equal(y.ask(8, now), undefined);
    } finally { Date.now = real; }
  }
  const silent = await wholeDay(20, 0);
  assert.equal(silent.refused, null), assert.equal(silent.ended, null);  // (a day's share is not used up by holding rooms)
  assert.equal(silent.honest, 240);
  assert.ok(silent.slow > 14300 && silent.slow <= 14400, String(silent.slow));  // (and who plays is counted in full)
  assert.ok(silent.seconds < 15000, String(silent.seconds));
  const busy = await wholeDay(3, 9000);  // (rooms that are really kept awake cost what they cost)
  assert.equal(busy.refused, null), assert.equal(busy.ended, null);
  assert.ok(busy.seconds > 3 * 3600 * core.HOURS_PER_GROUP, String(busy.seconds));
  // what a room counted is still known after it slept, and after one has left
  const both = [0, 1].map(() => { const s = { state: {}, on: true, send() {}, close() { s.on = false; }, open: () => s.on, seen: () => 0, same: o => o === s }; return s; });
  let r = new core.Room(() => both);
  both.forEach(s => r.enter(s));
  for (let i = 0; i < 5; i++) r.message(both[0], record(255, [1]));
  r = new core.Room(() => both), r.message(both[1], record(255, [1])), r.leave(both[0]);
  assert.equal(new core.Room(() => both).carried().sent, 6);
  r.leave(both[1]), assert.equal(r.carried().sent, 6);
  // an hour of silence between two messages is ten seconds of running
  both.forEach(s => { s.on = true, s.state = {}; });
  const clock = Date.now, began = clock();
  r = new core.Room(() => both), both.forEach(s => r.enter(s));
  try { Date.now = () => began + 3600000, r.message(both[0], record(255, [1])); } finally { Date.now = clock; }
  assert.equal(r.carried().seconds, 10);
  console.log('  core: held rooms do not use up the day; slow players are not put out');
}

// Rooms on a relay whose clock for them runs 60 times faster (a second is a minute) and which has a tenth of a day
async function paced(name, base, from) {
  let house = 1;
  const at = path => new Player(base.replace('http', 'ws') + path, { [from]: `10.${(house >> 8) + 20}.7.${house++ & 255}` });
  const lobby = async (kind, what = 'host') => {
    for (let i = 1; ; i++) {  // (once in a while an address is in the group of one whose share is used up: then another one's)
      const p = at('/1/lobby/' + core.GAMES[0]);
      try { await p.opened; } catch (e) { if (i < 3) continue; throw e; }
      p.send(`hello ${what} ${kind}`);
      return p;
    }
  };
  const meet = async word => {
    const two = [await lobby(word), await lobby(word, 'seek')], ids = await Promise.all(two.map(p => p.next()));
    two.forEach(p => p.ws.close());
    assert.match(ids[0], /^room /), assert.equal(ids[0], ids[1]);
    const in_room = ids.map(id => at('/1/room/' + id.slice(5)));
    await Promise.all(in_room.map(p => p.opened));
    return in_room;
  };
  let over = false, words = 0x10;
  const word = () => (words++).toString(16).padStart(4, '0');
  const pings = async p => { while (!over && !p.code) p.send('ping'), await sleep(300); };
  // nine rooms held open with nothing but "ping", each opened again when it ends
  const holds = Array.from({ length: 9 }, async () => {
    let n = 0;
    while (!over) {
      const two = await meet(word());
      two.forEach(pings);
      for (const p of two) while (!over && !p.code) await sleep(50);
      if (!over) two.forEach(p => assert.equal(p.code, 1001)), n++;
      two.forEach(p => p.ws.close());
    }
    return n;
  });
  // two in the game's room, choosing for a long time: only small signs of life
  const slow = await meet('ff'), began = Date.now();
  let played = 0;
  const signs = (async () => {
    for (let i = 0; !over && !slow.some(p => p.code); i++) slow[i & 1].send(record(255, [6])), await sleep(50), played = Date.now() - began;
  })();
  while (Date.now() - began < 18000) {
    const p = await lobby(word());                 // (somebody new always gets in)
    await sleep(500);
    assert.ok(!p.all.length && !p.code, 'refused: ' + p.all), p.ws.close();
    assert.ok(!slow.some(s => s.code), `slow players put out after ${played} ms`);
  }
  await Promise.race([Promise.all(slow.map(p => p.closed)), sleep(30000)]);
  over = true;
  const closed = await Promise.all(holds);
  await signs;
  assert.ok(closed.every(n => n >= 1), String(closed));
  assert.ok(slow[0].all.concat(slow[1].all).includes('no 429'));  // (a tenth of a group's day: 24 of these minutes)
  assert.ok(played > 23000 && played < 36000, String(played));
  slow.forEach(p => p.ws.close());
  console.log(`  ${name}: silent rooms end and cost nothing, slow players stay until their share is used up`);
}

// ---- server.js
const start = async (...options) => {
  const child = spawn(process.execPath, [file('server.js'), '--listen', `127.0.0.1:${port(0)}`, '--data', ':memory:', ...options], { stdio: ['ignore', 'pipe', 'inherit'] });
  return [child, await new Promise(ok => child.stdout.on('data', d => ok(+/\((\d+)\)/.exec(d)[1])))];
};
const upgrade = (path, more = '') => `GET ${path} HTTP/1.1\r\nHost: a\r\n${more}Upgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: AAAAAAAAAAAAAAAAAAAAAA==\r\n\r\n`;
{
  const [child, port] = await start();
  try {
    const status = (path, options) => fetch(`http://127.0.0.1:${port}${path}`, options).then(r => r.status);
    assert.equal(await status('/1/pass/junk', { method: 'POST', body: new Uint8Array(18).fill(1) }), 404);
    for (const g of core.GAMES) assert.equal(await status('/1/lobby/' + g), g === core.PASS_ONLY ? 404 : 426);
    const files = () => readdirSync(`/proc/${child.pid}/fd`).length;
    if (process.platform === 'linux') {
      const before = files(), held = [];
      for (let i = 0; i < 300; i++) {  // (they never close their side)
        const s = connect({ port, host: '127.0.0.1', allowHalfOpen: true });
        s.on('error', () => {}), s.on('data', () => {}), s.write(upgrade('/1/lobby/junk')), held.push(s);
      }
      await sleep(500);
      const most = files() - before;
      await sleep(3000);
      assert.ok(most <= 40 && files() - before <= 2, `${most} files open, then ${files() - before}`);
      held.forEach(s => s.destroy());
    }
    console.log('  server.js: only this project\'s games; refused connections go');
  } finally { child.kill(); }
}
{
  const [child, port] = await start('--share', '0.00011', '--proxy');
  try {
    let n = 0;  // (each from another address; the lines stay open: this day is over after one visit's seconds too)
    const ask = () => new Promise(ok => {
      const s = connect(port, '127.0.0.1');
      s.once('data', d => ok(String(d))), s.on('error', () => {}), s.write(upgrade('/1/lobby/' + core.GAMES[0], `X-Forwarded-For: 10.1.0.${++n}\r\n`));
    });
    assert.match(await ask(), / 101 /), assert.match(await ask(), / 101 /), assert.match(await ask(), / 101 /);
    assert.match(await ask(), / 509 [^]*free share is used up/);
    console.log('  server.js: a day that is used up says so');
  } finally { child.kill(); }
}
{
  // (the players' addresses come as from a proxy)
  const [child, port] = await start('--tries', '100000', '--proxy', '--games', '*', '--hold', String(HOLD));
  try {
    await suite('server.js', `http://127.0.0.1:${port}`, { from: 'X-Forwarded-For', more: async (test, { lobby, pair }) => {
      const raw = (path, then) => new Promise(ok => {
        const s = connect(port, '127.0.0.1');
        s.on('error', () => {}), s.on('close', ok);
        s.write(upgrade(path));
        s.once('data', () => then(s));
      });
      await test('broken framing is cut off', async () => {
        await raw('/1/lobby/g-1', s => s.write(Buffer.from([0x81, 0x02, 0x41, 0x41])));      // not masked
        await raw('/1/lobby/g-1', s => s.write(Buffer.from([0x82, 0xFF, 1, 1, 1, 1, 1, 1])));  // huge
        await raw('/1/lobby/g-1', s => s.write(Buffer.from([0x80, 0x80, 0, 0, 0, 0])));        // goes on with nothing
        for (let i = 0; i < 20; i++) await raw('/1/lobby/g-1', s => { s.write(crypto.getRandomValues(new Uint8Array(3000))); s.end(); });
      });
      if (process.env.LONG) await test('somebody who takes nothing and says nothing is gone after a while', async () => {
        const a = await lobby('s-1'), b = await lobby('s-1', SEEK), id = (await a.next()).slice(5);
        await b.next();
        raw('/1/room/' + id, s => s.pause());
        await sleep(100);
        const x = new Player(`ws://127.0.0.1:${port}/1/room/${id}`);
        await x.opened;
        const until = Date.now() + 100000;
        while (!x.all.includes('out 0') && Date.now() < until && !x.code) {
          for (let i = 0; i < 14; i++) x.send(record(255, new Uint8Array(4096)));
          x.send('ping');
          await sleep(1000);
        }
        assert.ok(x.all.includes('out 0'));
        x.ws.close();
        (await pair('s-1')).slice(0, 2).forEach(p => p.ws.close());
      });
    } });
  } finally { child.kill(); }
}
{
  const [child, port] = await start('--pace', '60', '--share', '0.1', '--tries', '100000', '--proxy');
  try { await paced('server.js', `http://127.0.0.1:${port}`, 'X-Forwarded-For'); } finally { child.kill(); }
}

// ---- worker.js, as wrangler.toml says
if (!process.env.WRANGLER) {
  console.log('  worker.js: not tested (WRANGLER=<path of wrangler/bin/wrangler.js>)');
} else {
  const dev = async (more, f) => {
    const at = port(20000 + crypto.getRandomValues(new Uint16Array(1))[0] % 10000), keep = mkdtempSync(tmpdir() + '/relay-');
    const child = spawn(process.execPath, [process.env.WRANGLER, 'dev', '--local', '--ip', '127.0.0.1', '--port', String(at), '--persist-to', keep, '--show-interactive-dev-session=false', ...more],
      { cwd: file('.'), stdio: ['ignore', 'pipe', 'pipe'], env: { ...process.env, WRANGLER_SEND_METRICS: 'false', CLOUDFLARE_CF_FETCH_ENABLED: 'false', CI: '1' } });
    let said = '';
    for (const s of [child.stdout, child.stderr]) s.on('data', d => said += d);
    const base = `http://127.0.0.1:${at}`;
    try {
      for (let i = 0; ; i++) {
        await sleep(500);
        if (await fetch(base).then(r => r.ok, () => false)) break;
        assert.ok(i < 80, 'it does not start: ' + said);
      }
      await f(base);
    } catch (e) { console.log(said.slice(-3000)); throw e; } finally { child.kill('SIGINT'); await sleep(1500); rmSync(keep, { recursive: true, force: true }); }
  };
  await dev(['--var', 'GAMES:*', '--var', 'HOLD_MS:' + HOLD], base => suite('worker.js', base, { more: async (test, { lobby }) => {
    await test('who waits is still found after the lobby slept', async () => {
      const a = await lobby('h-1', 'hello host 1 6161');
      await sleep(15000);  // (it leaves the memory after 10 s without anything to do)
      const b = await lobby('h-1', 'hello seek 1 6161');
      assert.equal(await a.next(), await b.next());
      const c = await lobby('h-1', 'hello seek 1 6161');
      await sleep(12000);
      assert.equal(await b.next(HOLD), 'part');      // (its clock goes on too)
      for (const p of [a, b, c]) p.ws.close();
    });
  } }));
  await dev(['--var', 'PACE:60', '--var', 'DAY_SHARE:0.1'], base => paced('worker.js', base, 'CF-Connecting-IP'));
  await dev(['--var', 'DAY_SHARE:0.001'], async base => {
    const p = new Player(base.replace('http', 'ws') + '/1/lobby/' + core.GAMES[0], { 'CF-Connecting-IP': '10.2.0.1' });
    await p.opened;
    const t = Date.now();
    let over = false;
    p.next(60000).then(m => over = m, () => 0);
    while (!over && Date.now() - t < 50000) p.send('hello none'), await sleep(2000);
    assert.equal(over, 'no 429');  // (the day's account hears of the lobby's time: Day must pass lobby() on)
    console.log('  worker.js: who keeps the lobby awake uses up their share');
  });
  await dev(['--var', 'DAY_SHARE:0.00016'], async base => {
    let n = 0;
    const ask = path => new Promise(ok => {
      const s = connect(+new URL(base).port, '127.0.0.1');
      s.once('data', d => (ok(String(d)), s.destroy())), s.write(upgrade(path, `CF-Connecting-IP: 10.1.0.${++n}\r\n`));
    });
    assert.match(await ask('/1/lobby/junk'), / 404 /);
    let r = '';
    for (let i = 0; i < 5 && !/ 509 /.test(r); i++) r = await ask('/1/lobby/' + core.GAMES[0]), assert.match(r, / 101 | 509 /);
    assert.match(r, / 509 /);
    console.log('  worker.js: only this project\'s games; a day that is used up says so');
  });
}
console.log('all good');
process.exit(0);

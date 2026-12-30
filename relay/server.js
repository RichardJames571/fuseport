// The relay on any computer, for tests and for people who want their own: node server.js [options]
//   --listen 127.0.0.1:24874   where it takes connections (behind a proxy that does the encryption: README.md)
//   --data <file>              the StreetPass messages: relay.db in this folder unless told otherwise, ":memory:" for none
//   --proxy                    the proxy in front says who a player is (X-Forwarded-For): only when nobody can go around it
//   --games "<name> <name>"    only these, "*" for any: this project's own unless told otherwise
//   --delay <ms>               tests: what goes to players waits this long
//   --tries <n>                tests: connections a minute from one address
//   --hold <ms>                tests: how long two who were put together have for joining, when others wait
//   --pace <n>                 tests: a room's times (when it is silent, how long it ran) go by so many times faster
//   --share <n>                tests: a day's share as on Cloudflare, this part of it (0: no limit, as usual here)
import { createHash } from 'node:crypto';
import { createServer } from 'node:http';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
process.removeAllListeners('warning');  // (node:sqlite calls itself experimental)
const { DatabaseSync } = await import('node:sqlite');
import * as core from './core.js';

const { values: opt } = parseArgs({ options: {
  listen: { type: 'string', default: '127.0.0.1:24874' },
  data: { type: 'string', default: fileURLToPath(new URL('relay.db', import.meta.url)) },
  proxy: { type: 'boolean', default: false },
  games: { type: 'string', default: '' },
  delay: { type: 'string', default: '0' },
  share: { type: 'string', default: '0' },
  hold: { type: 'string', default: String(core.HOLD_MS) },
  pace: { type: 'string', default: '1' },
  tries: { type: 'string', default: String(core.TRIES_A_MINUTE) } } });
const delay = +opt.delay, welcome = core.games(opt.games);
const UNSENT_MOST = 512 * 1024;  // a player who takes nothing any more
const OPEN_PER_ADDRESS = 12;
const TCP_PER_ADDRESS = 32, TCP_MOST = 10000;  // before anything is asked
const REFUSED_MS = 2000;  // a refused player has this long to read why

const db = new DatabaseSync(opt.data);
db.exec('PRAGMA journal_mode = WAL');
db.exec('PRAGMA secure_delete = ON');
const gate = new core.Gate(+opt.tries);
const places = { lobby: new Map(), room: new Map(), pass: new Map() };
const from = new Map();  // address -> open connections
const run = (base, change = q => q) => (sql, ...v) => {
  const q = base.prepare(change(sql));
  return /^SELECT|RETURNING/.test(sql) ? q.all(...v) : (q.run(...v), []);
};
const day = new core.Day(run(new DatabaseSync(':memory:')), +opt.share ? { share: +opt.share } : { free: false });

function place(kind, name) {
  let p = places[kind].get(name);
  if (p) return p;
  if (kind === 'pass') {
    // (tables for each game: the name has only letters, digits, '.' and '-')
    if (db.prepare("SELECT COUNT(*) AS n FROM sqlite_master WHERE type = 'table' AND name LIKE 'pass %' AND name != ?").get('pass ' + name).n >= core.TABLES_MOST)
      throw new Error('too many games');
    p = new core.Passes(run(db, sql => sql.replace(/\b(pass_at|pass|came)\b/g, (_, t) => `"${t} ${name}"`)));
  } else {
    const sockets = new Set();
    p = kind === 'room' ? new core.Room(() => [...sockets], +opt.pace)
      : new core.Lobby(() => [...sockets], groups => day.open(groups), ms => setTimeout(() => p.due(true), ms).unref(), +opt.hold,
        (grp, seconds) => day.lobby(grp, seconds));
    p.set = sockets;
  }
  places[kind].set(name, p);
  return p;
}

// One WebSocket (RFC 6455), the server's side
class Sock {
  state = {};
  parts = null;
  buffer = Buffer.alloc(0);
  heard = Date.now();
  closed = false;
  constructor(tcp) { this.tcp = tcp; }
  same(o) { return this === o; }
  open() { return !this.closed; }
  seen() { return this.heard; }
  frame(op, d) {
    const head = d.length < 126 ? Buffer.from([0x80 | op, d.length])
      : d.length < 65536 ? Buffer.from([0x80 | op, 126, d.length >> 8, d.length & 255])
      : null;
    if (!head || this.tcp.destroyed) return;
    const all = Buffer.concat([head, d]);
    const go = () => {
      if (this.tcp.destroyed) return;
      this.tcp.write(all);
      if (this.tcp.writableLength > UNSENT_MOST) this.tcp.destroy();
    };
    if (delay) setTimeout(go, delay); else go();
  }
  send(d) { if (!this.closed) this.frame(typeof d === 'string' ? 1 : 2, Buffer.from(d)); }
  close(code, why) {
    if (this.closed) return;
    this.closed = true;
    this.frame(8, Buffer.concat([Buffer.from([code >> 8, code & 255]), Buffer.from(why)]));
    setTimeout(() => this.tcp.destroy(), delay + 1000);
  }
  // bytes from the player -> message(text or bytes) for each whole one
  take(d, message) {
    this.buffer = this.buffer.length ? Buffer.concat([this.buffer, d]) : d;
    while (!this.closed) {
      const b = this.buffer;
      if (b.length < 2) return;
      const op = b[0] & 15, fin = b[0] >> 7;
      let n = b[1] & 127, at = 2;
      if (b[0] & 0x70 || !(b[1] & 128) || n === 127) return this.close(1002, 'not understood');
      if (n === 126) {
        if (b.length < 4) return;
        n = b.readUInt16BE(2), at = 4;
      }
      if (n > core.FRAME_MOST) return this.close(1009, 'too big');
      if (b.length < at + 4 + n) return;
      const body = Buffer.from(b.subarray(at + 4, at + 4 + n));
      for (let i = 0; i < n; i++) body[i] ^= b[at + (i & 3)];
      this.buffer = b.subarray(at + 4 + n);
      this.heard = Date.now();
      if (op >= 8) {
        if (!fin || n > 125) return this.close(1002, 'not understood');
        if (op === 8) return this.close(1000, '');
        if (op === 9) this.frame(10, body);
        continue;
      }
      if (op > 2 || (op === 0) !== !!this.parts) return this.close(1002, 'not understood');
      if (op) this.parts = { op, all: [], size: 0 };
      this.parts.all.push(body);
      this.parts.size += n;
      if (this.parts.size > core.FRAME_MOST || this.parts.all.length > 64) return this.close(1009, 'too big');
      if (!fin) continue;
      const whole = Buffer.concat(this.parts.all), text = this.parts.op === 1;
      this.parts = null;
      if (!text) message(new Uint8Array(whole));
      else if (whole.toString() === 'ping') this.send('pong');
      else message(whole.toString());
    }
  }
}

const who = r => (opt.proxy && String(r.headers['x-forwarded-for'] || '').split(',').pop().trim()) || r.socket.remoteAddress || '';
// {kind, name} when it may go on, else {status}
function checked(request) {
  const r = core.route((request.url || '').split('?')[0]);
  if (r.status) return r;
  if (!gate.allows(who(request))) return { status: 429 };
  if (r.kind !== 'room' && !welcome(r.name, r.kind)) return { status: 404 };
  return r;
}

const server = createServer({ requestTimeout: 15000, headersTimeout: 10000, maxHeaderSize: 8192 }, (request, response) => {
  const answer = (status, body) => {
    if (status >= 400) response.setHeader('Connection', 'close');
    response.writeHead(status).end(body || core.says[status]);
  };
  const { kind, name, status } = checked(request);
  if (status) return answer(status);
  if (kind !== 'pass') return answer(426);
  if (request.method !== 'POST') return answer(405);
  const parts = [];
  let size = 0;
  request.on('data', d => {
    size += d.length;
    if (size <= core.PASS_POST_MOST) parts.push(d);
    else if (!response.headersSent) answer(413), request.destroy();
  });
  request.on('error', () => {});
  request.on('end', async () => {
    try {
      const r = await place('pass', name).post(Buffer.concat(parts), await core.group(who(request), day.key()));
      answer(r.status, r.body);
    } catch { answer(503); }
  });
});

server.on('upgrade', async (request, tcp, head) => {
  tcp.on('error', () => {});
  // (node watches the connection no longer: one whose other side never closes would stay for ever)
  const refuse = status => {
    tcp.end(`HTTP/1.1 ${status} No\r\nConnection: close\r\nContent-Length: ${core.says[status].length}\r\n\r\n${core.says[status]}`);
    tcp.resume();
    setTimeout(() => tcp.destroy(), REFUSED_MS);
  };
  const key = request.headers['sec-websocket-key'];
  const { kind, name, status } = checked(request);
  if (status) return refuse(status === 200 ? 400 : status);
  if (kind === 'pass' || !key || request.headers['sec-websocket-version'] !== '13') return refuse(400);
  const address = core.household(who(request)), grp = await core.group(address, day.key());
  if (kind === 'room' && !await core.goodRoom(day.key(), name)) return refuse(403);
  if (tcp.destroyed) return;
  if ((from.get(address) || 0) >= OPEN_PER_ADDRESS) return refuse(429);  // (nothing below waits)
  if (kind === 'room' && !places.room.has(name) && !day.begin(name)) return refuse(409);
  const p = place(kind, name), no = p.refuses(grp) || (kind === 'lobby' && day.ask(grp));
  if (no) {
    if (!p.set.size) places[kind].delete(name);
    return refuse(no);
  }
  tcp.setNoDelay(true);
  tcp.setTimeout(0);
  tcp.write('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: '
    + createHash('sha1').update(key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64') + '\r\n\r\n');
  from.set(address, (from.get(address) || 0) + 1);
  const s = new Sock(tcp);
  p.set.add(s);
  p.enter(s, grp);
  const take = d => s.take(d, m => p.message(s, m));
  tcp.on('data', take);
  tcp.on('end', () => tcp.destroy());
  tcp.on('close', () => {
    s.closed = true;
    p.leave?.(s);
    p.set.delete(s);
    if (!p.set.size) {
      places[kind].delete(name);
      if (kind === 'room') day.report(name, p.carried(), true);
    }
    const n = from.get(address) - 1;
    if (n) from.set(address, n); else from.delete(address);
  });
  if (head.length) take(head);
});

setInterval(() => {
  for (const [id, r] of places.room) {
    r.sweep();
    if (Date.now() - (r.said ||= Date.now()) < core.REPORT_MS / +opt.pace) continue;
    r.said = Date.now();
    const no = day.report(id, r.carried(), false);
    if (no) r.end(no);
  }
  for (const l of places.lobby.values())
    for (const s of l.set) if (Date.now() - s.seen() > core.QUIET_MS) s.close(1001, 'gone quiet');
}, 20000 / +opt.pace).unref();

// Counted from the start, whatever comes of them. (Behind a proxy all come from the proxy)
const tcps = new Map();
server.maxConnections = TCP_MOST;
server.on('connection', tcp => {
  if (opt.proxy) return;
  const address = core.household(tcp.remoteAddress || ''), n = (tcps.get(address) || 0) + 1;
  tcps.set(address, n);
  tcp.on('close', () => { const k = tcps.get(address) - 1; if (k) tcps.set(address, k); else tcps.delete(address); });
  if (n > TCP_PER_ADDRESS) tcp.destroy();
});

const cut = opt.listen.lastIndexOf(':');
server.listen(+opt.listen.slice(cut + 1), opt.listen.slice(0, cut).replace(/[[\]]/g, ''), () =>
  console.log(`The relay is running on ${opt.listen} (${server.address().port}).`));
for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => process.exit(0));

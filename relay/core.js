// What the relay does, without how it is run: worker.js puts it on Cloudflare, server.js on any computer.
// No text here says anything about a game's content: messages are passed on and kept as they are.
//
// The protocol, version 1 (the program's side: runtime/air_relay.cpp). <game> says who can meet: title and version.
//   wss /1/lobby/<game>   to the relay, whenever it changes and the player is alone (again):
//                           "hello host <kind> [word in hex]"  waits in a room of the game's own of that kind (hex)
//                           "hello seek <kind> [word in hex]"  looks for one: a host and a seeker of the same kind and
//                                                              word are put together, whoever waits longest first
//                           "hello play"                       the one who was found joined: both stay together
//                           "hello none"                       neither for now
//                         from it: "room <id> <n>": somebody was found for the n-th hello of this line (an older one
//                         does not count any more), both go there within a minute. "part": others wait and nobody
//                         joined yet: leave the room, and say hello again. The line stays open for all that
//   wss /1/room/<id>      only with an id the lobby gave out (signed, with its time). From it: "you <slot> <address>"; "in <slot> <address>" and "out <slot>" for the others
//                         both ways, binary: one or more of [from slot][to slot, 255 all][length, 16 bits][bytes]
//                         ("from" is written by the relay: nobody can speak for another player). To 254, 6 bytes: the
//                         address this player's console says it has, for all; without it the relay's holds
//   POST /1/pass/<game>   [1 sync, 2 forget][secret, 16 bytes][n][n marks of 8 bytes][own message, may be missing]
//                         answer: [n], then n times [mark, 8 bytes][length, 16 bits][bytes]
//   "ping" gets "pong", on either wss. Numbers are little endian. A "no" is an HTTP status: 410 another version,
//   429 too many from there, 503 no room now, 509 the day's share is used up, 409 this room is full (or over), 403 not
//   an id of ours. Where the line is open already it is said as "no <status>". A close with 1008: too much was sent.

export const VERSION = 1;
export const PASS_MOST = 1100;               // a StreetPass message's bytes (runtime/air.h: kPassMost)
export const PASS_GIVEN = 5;                 // others' messages in one answer
export const PASS_HAD = 255;                 // marks a player may name
export const PASS_KEPT = 20000;              // messages kept for each game; then the oldest go
export const PASS_NEW_PER_GROUP = 8;         // new players a day from one group of addresses
export const PASS_PER_GROUP = 500;           // and exchanges a day (the program asks once an hour)
export const PASS_A_DAY = 5000;              // exchanges a day for each game. (One reads up to 331 rows, measured: together a
                                             // third of the 5 million of Cloudflare's day, which matches need too)
export const PASS_DAYS = 60;
export const PASS_POST_MOST = 18 + 8 * PASS_HAD + PASS_MOST;
export const BODY_MOST = 4096;               // one message (runtime/air.h: kMost)
export const FRAME_MOST = 16384;             // one WebSocket message, which holds a few of them
export const ROOM_MEMBERS = 2;
export const ROOM_HOURS = 6;                 // then the room closes
export const ROOM_OPENS_MS = 60000;          // an id opens its room this long
export const ROOMS_PER_GROUP = 3;            // open at once, from one group of addresses
export const ROOMS_A_DAY_PER_GROUP = 100;    // and in a day
export const WAIT_HOURS = 12;                // then a player who waits has to ask again
export const LOBBY_MOST = 2000;              // players who wait for the same game
export const LOBBY_PER_GROUP = 8;            // of them from one group of addresses (those who play stay in it too)
export const HOLD_MS = 45000;                // two who were put together have this long for joining, when others wait
export const HOLD_DOUBLES = 4;               // ... doubled each time they part, so often at most (12 minutes)
export const PART_MS = 10000;                // who is asked to leave a room does it within this
export const HELLOS_BURST = 40, HELLO_MS = 5000;  // hellos at once, and for long one in this time
export const TRIES_A_MINUTE = 40;            // connections and posts from one address
export const TRIES_AN_HOUR = 300;
// What a player may send for long, and at once. A match was measured at 4 to 5 WebSocket messages and 1000 bytes a
// second from each (README.md); the program keeps itself under this (runtime/air_relay.cpp)
export const BYTES_A_SECOND = 16384, BYTES_BURST = 262144;
export const FRAMES_A_SECOND = 10, FRAMES_BURST = 300;
export const QUIET_MS = 70000;               // the program says "ping" every 20 s: gone after this long without one

// The day's share, for all players together. Cloudflare's free plan carries 100,000 requests and 13,000 GB-s a day (that
// is 104,000 s of an object of 128 MB): the relay stops itself before that, so that nothing fails halfway.
// NEW: no new matches from here on, ALL: matches that run are ended too. StreetPass has its own share (PASS_A_DAY).
export const DAY_REQUESTS_NEW = 60000, DAY_REQUESTS_ALL = 75000;
export const DAY_SECONDS_NEW = 70000, DAY_SECONDS_ALL = 85000;
export const DAY_PER_GROUP = 6000;           // of the requests, for one group of addresses
export const HOURS_PER_GROUP = 3;            // of playing in a day; matches that run get a third more of both
export const MESSAGES_AS_ONE = 20;           // Cloudflare counts this many WebSocket messages as one request
export const REPORT_MS = 5 * 60000;          // a room says this often what it used
// A room runs while messages come, and sleeps 10 s after the last one ("ping" does not wake it): it is counted so.
export const AWAKE_MS = 10000;
export const LOBBY_TELLS = 30;               // seconds a line kept its lobby awake: then the day's account hears of them
// Nobody plays in a room this long without a message: two who are in the game's room together say something every second,
// whatever they do there (uds.cpp tick()). Two who only met here, and wait or stand in a menu, may be silent: they
// lose nothing, their programs go back to the lobby by themselves.
export const ROOM_SILENT_MS = 4 * 60000;

// What the program asks for: rooms of the US and the EUR version (uds.cpp game_tag()), StreetPass (streetpass.cpp kGame)
export const GAMES = ['uds1-00040000001aa900', 'uds1-00040000001aaa00', 'dbfusions-2.2.0'];
export const PASS_ONLY = GAMES[2];           // (nobody meets there: no lobby)
export const TABLES_MOST = 16;               // StreetPass tables, where any game may come
// "": the ones above, "*": any (tests), else the names in it
export function games(text) {
  const names = (text || '').split(/[ ,]+/).filter(Boolean);
  return (name, kind) => names.includes('*') || ((names.length ? names : GAMES).includes(name) && !(kind === 'lobby' && name === PASS_ONLY));
}

export const says = { 101: 'Switching Protocols', 200: 'The relay is running.', 400: 'Not understood.', 403: 'Not an open room.',
  404: 'Nothing here.', 405: 'Not understood.', 409: 'This room is full.', 410: 'Another version of the relay.',
  413: 'Too big.', 426: 'For the program only.', 429: 'Too many from here.', 503: 'No room now.',
  509: "Today's free share is used up. It goes on at 0:00 UTC." };

const hex = b => Array.from(b, v => v.toString(16).padStart(2, '0')).join('');
const random = n => crypto.getRandomValues(new Uint8Array(n));
const unhex = s => Uint8Array.from(s.match(/../g) || [], v => parseInt(v, 16));
async function sha256(bytes) { return new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)); }

// "/1/room/<id>" -> {kind, name}, or {status} with what to answer
export function route(path) {
  const m = /^\/(\d{1,4})\/(lobby|room|pass)\/([^/]*)$/.exec(path);
  if (!m) return { status: path === '/' ? 200 : 404 };
  if (+m[1] !== VERSION) return { status: 410 };
  if (!(m[2] === 'room' ? /^[0-9a-f]{64}$/ : /^[0-9A-Za-z.-]{1,64}$/).test(m[3])) return { status: 400 };
  return { kind: m[2], name: m[3] };
}

// A room's id: [time, 4 bytes][chance, 12 bytes][signature of both, 16 bytes]
export const newKey = () => hex(random(32));
async function sign(key, b) {
  const k = await crypto.subtle.importKey('raw', unhex(key), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return new Uint8Array(await crypto.subtle.sign('HMAC', k, b)).subarray(0, 16);
}
export async function newRoom(key, now = Date.now()) {
  const b = new Uint8Array(16), t = Math.floor(now / 1000);
  b.set([t >>> 24, t >>> 16, t >>> 8, t]), b.set(random(12), 4);
  return hex(b) + hex(await sign(key, b));
}
export async function goodRoom(key, id, now = Date.now()) {
  const b = unhex(id), ours = await sign(key, b.subarray(0, 16));
  let differs = 0;
  for (let i = 0; i < 16; i++) differs |= ours[i] ^ b[16 + i];
  const age = now - ((b[0] << 24 | b[1] << 16 | b[2] << 8 | b[3]) >>> 0) * 1000;
  return !differs && age > -5000 && age < ROOM_OPENS_MS;
}

// An address as it is counted: an IPv6 household has 2^64 of them
export function household(address) {
  if (!address.includes(':') || address.startsWith('::ffff:')) return address;
  const [head, tail = ''] = address.toLowerCase().split('::');
  const h = head ? head.split(':') : [], t = tail ? tail.split(':') : [];
  const all = address.includes('::') ? [...h, ...Array(Math.max(0, 8 - h.length - t.length)).fill('0'), ...t] : h;
  return all.slice(0, 4).map(v => v.replace(/^0+(?=.)/, '')).join(':');
}

// One of 4096 groups, each shared by about a million IPv4 addresses: it can limit a flood, and tells nobody's address.
// Mixed with the relay's own key, so that nobody else can work out which addresses. (IPv6: one customer may have a /48)
export async function group(address, key) {
  let a = household(address);
  if (a.includes(':') && !a.startsWith('::ffff:')) a = a.split(':').slice(0, 3).join(':');
  const h = await sha256(new TextEncoder().encode(key + ' ' + a));
  return (h[0] << 4) | (h[1] >> 4);
}

// How often an address may ask. In memory for an hour, never written anywhere
export class Gate {
  constructor(most = TRIES_A_MINUTE) {
    this.spans = [[60000, most], [3600000, Math.max(most, TRIES_AN_HOUR)]].map(([ms, n]) => ({ ms, n, since: 0, seen: new Map() }));
  }
  allows(address, now = Date.now()) {
    const key = household(address);
    let yes = true;
    for (const s of this.spans) {
      if (now - s.since > s.ms || s.seen.size > 50000) s.seen.clear(), s.since = now;
      const n = (s.seen.get(key) || 0) + 1;
      s.seen.set(key, n);
      yes &&= n <= s.n;
    }
    return yes;
  }
}

// The one account of all rooms: what the day's share still allows, who has how many open, and the key that signs their
// ids. Of a room it knows the id, its players' groups and how much it carried, until it ends; the day's sums go at 0:00
// UTC. exec: as for Passes. free: false counts groups only (one's own computer has no day's share)
export class Day {
  constructor(exec, { free = true, messages = MESSAGES_AS_ONE, share = 1 } = {}) {
    this.exec = exec;
    this.free = free;
    this.messages = messages;
    this.share = share;  // (tests: a small day)
    exec('CREATE TABLE IF NOT EXISTS word (name TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID');
    exec('CREATE TABLE IF NOT EXISTS used (grp INTEGER PRIMARY KEY, requests REAL NOT NULL, seconds REAL NOT NULL, rooms INTEGER NOT NULL)');
    exec('DROP TABLE IF EXISTS room');  // (an older version's)
    exec(`CREATE TABLE IF NOT EXISTS open_room (id TEXT PRIMARY KEY, a INTEGER NOT NULL, b INTEGER NOT NULL, until INTEGER NOT NULL,
          sent INTEGER NOT NULL, seconds REAL NOT NULL) WITHOUT ROWID`);
  }
  word(name) { return this.exec('SELECT value FROM word WHERE name = ?', name)[0]?.value; }
  keep(name, value) { this.exec('INSERT OR REPLACE INTO word (name, value) VALUES (?, ?)', name, value); }
  key() {
    let k = this.word('key');
    if (!k) this.keep('key', k = newKey());
    return k;
  }
  // (-1: everybody together)
  add(grp, requests, seconds = 0, rooms = 0) {
    this.exec(`INSERT INTO used (grp, requests, seconds, rooms) VALUES (?, ?, ?, ?) ON CONFLICT (grp) DO UPDATE SET
      requests = requests + excluded.requests, seconds = seconds + excluded.seconds, rooms = rooms + excluded.rooms`, grp, requests, seconds, rooms);
  }
  used(grp) { return this.exec('SELECT requests, seconds, rooms FROM used WHERE grp = ?', grp)[0] || { requests: 0, seconds: 0, rooms: 0 }; }
  today(now) {
    const day = String(Math.floor(now / 86400000));
    if (this.word('day') !== day) this.exec('DELETE FROM used'), this.keep('day', day);
  }
  // Open rooms count with the most they can use until they say it
  over(now) {
    if (!this.free) return false;
    const u = this.used(-1), open = this.exec('SELECT COUNT(*) AS n FROM open_room WHERE until > ?', now)[0].n, s = REPORT_MS / 1000;
    return u.requests + open * ROOM_MEMBERS * s * FRAMES_A_SECOND / this.messages > DAY_REQUESTS_NEW * this.share
      || u.seconds + open * s > DAY_SECONDS_NEW * this.share;
  }
  much(u, part) {
    return this.free && (u.requests > DAY_PER_GROUP * this.share * part || u.seconds > HOURS_PER_GROUP * 3600 * this.share * part);
  }
  // somebody of that group comes to a lobby. undefined: yes; else the status that says no
  ask(grp, now = Date.now()) {
    this.today(now);
    if (this.over(now)) return 509;
    const u = this.used(grp);
    if (u.rooms >= ROOMS_A_DAY_PER_GROUP || this.much(u, 1)) return 429;
    for (const g of [-1, grp]) this.add(g, 3);  // (this question, the lobby's connection, a look at the key)
  }
  // Somebody of that group kept a lobby awake for so many seconds. 0: go on, else the status that ends their line
  lobby(grp, seconds, now = Date.now()) {
    this.today(now);
    for (const g of [-1, grp]) this.add(g, 1, seconds);
    if (this.free && this.used(-1).seconds >= DAY_SECONDS_ALL * this.share) return 509;
    return this.much(this.used(grp), 4 / 3) ? 429 : 0;
  }
  // Two were found. {room}, or {no: status, who: 0 or 1 for the one it is about}
  async open(groups, now = Date.now()) {
    const room = await newRoom(this.key(), now);  // (nothing below waits: two cannot come between each other)
    this.today(now);
    if (this.over(now)) return { no: 509 };
    this.exec('DELETE FROM open_room WHERE until < ?', now);
    const each = [...new Set(groups)];
    for (const g of each)
      if (this.used(g).rooms >= ROOMS_A_DAY_PER_GROUP || this.much(this.used(g), 1) || this.exec('SELECT COUNT(*) AS n FROM open_room WHERE a = ? OR b = ?', g, g)[0].n >= ROOMS_PER_GROUP)
        return { no: 429, who: groups.indexOf(g) };
    this.exec('INSERT INTO open_room (id, a, b, until, sent, seconds) VALUES (?, ?, ?, ?, 0, 0)', room, ...groups, now + ROOM_OPENS_MS + 15000);
    for (const g of [-1, ...each]) this.add(g, 6, 0, 1);  // (this one, two connections, the first and the last word)
    return { room };
  }
  // A room's first player is there: false when it was not given out, or is over
  begin(id, now = Date.now()) {
    if (!this.exec('SELECT 1 FROM open_room WHERE id = ? AND until > ?', id, now).length) return false;
    this.exec('UPDATE open_room SET until = ? WHERE id = ?', now + REPORT_MS + 60000, id);
    return true;
  }
  // What the room carried so far (Room.carried()); end: it is over. 0: it goes on, else the status with which it has to close now
  report(id, { sent, seconds }, end, now = Date.now()) {
    this.today(now);
    const [r] = this.exec('SELECT a, b, sent, seconds FROM open_room WHERE id = ?', id);
    if (!r) return 503;
    if (end) this.exec('DELETE FROM open_room WHERE id = ?', id);
    else this.exec('UPDATE open_room SET until = ?, sent = ?, seconds = ? WHERE id = ?', now + REPORT_MS + 60000, Math.max(sent, r.sent), Math.max(seconds, r.seconds), id);
    for (const g of new Set([-1, r.a, r.b])) this.add(g, Math.max(0, sent - r.sent) / this.messages + 2, Math.max(0, seconds - r.seconds));
    const u = this.used(-1);
    if (this.free && (u.requests >= DAY_REQUESTS_ALL * this.share || u.seconds >= DAY_SECONDS_ALL * this.share)) return 509;
    return [r.a, r.b].some(g => this.much(this.used(g), 4 / 3)) ? 429 : 0;
  }
}

// "no" on a line that is open already
function no(sock, status) {
  sock.send('no ' + status);
  sock.close(1013, says[status]);
}

// A socket here: send(text or bytes), close(code, why), state (an object; "state =" keeps it), seen() (its last sign
// of life, ms), open(). sockets(): all that are connected.
// open: Day's, or what asks it
// later(ms): calls due(true) after that time
// used(group, seconds): Day's lobby(), or what asks it
export class Lobby {
  constructor(sockets, open, later, hold = HOLD_MS, used) { Object.assign(this, { sockets, open, later, hold, used, next: 0, last: 0 }); }

  // undefined: come in; else the HTTP status that says no
  refuses(grp) {
    const all = this.sockets().filter(s => s.open());
    if (all.length >= LOBBY_MOST) return 503;
    if (all.filter(s => s.state.group === grp).length >= LOBBY_PER_GROUP) return 429;
  }
  enter(sock, grp) { sock.state = { group: grp, at: Date.now(), id: hex(random(4)), had: [], met: 0, awake: this.woke() }; }
  // seconds it is awake for this: the time since the last one, or a whole wake
  woke() {
    const now = Date.now(), ms = Math.min(AWAKE_MS, now - this.last);
    this.last = now;  // (0 when it slept meanwhile)
    return ms / 1000;
  }

  async message(sock, data) {
    sock.state = { ...sock.state, awake: (sock.state.awake || 0) + this.woke() };
    await this.hear(sock, data);
    await this.tell(sock, LOBBY_TELLS);
  }
  async tell(sock, least = 0) {
    const { awake = 0, group } = sock.state;
    if (!this.used || awake <= least) return;
    sock.state = { ...sock.state, awake: 0 };
    let status = 0;
    try { status = await this.used(group, awake); } catch { /* (Cloudflare's own no: it ends the lobby by itself) */ }
    if (status && sock.open()) no(sock, status);
  }
  leave(sock) { return this.tell(sock); }

  // state: id, want ("host", "seek", ""), key (kind and word), since (that hello), waits; link: the id of who was found,
  // linked: when; had: the last ones who were found, met: how many of them in vain; told: when "part" was said;
  // alone: since when the other one is gone or has moved on; awake: seconds the day's account has not heard of
  async hear(sock, data) {
    const m = typeof data === 'string' && /^hello (?:(none|play)|(host|seek) ([0-9a-f]{1,16}(?: (?:[0-9a-f]{2}){1,96})?))$/.exec(data);
    if (!m) return sock.close(1002, 'not understood');
    const old = sock.state, now = Date.now();
    const may = Math.min(HELLOS_BURST, (old.may ?? HELLOS_BURST) + (now - (old.since || now)) / HELLO_MS) - 1;
    if (may < 0) return sock.close(1008, 'too much');
    const s = { ...old, may, since: now, said: (old.said || 0) + 1, waits: false, plays: m[1] === 'play' };
    if (s.plays) return void (sock.state = { ...s, met: 0, had: old.had.filter(id => id !== old.link) });  // (it may not be true)
    sock.state = { ...s, told: undefined, alone: undefined, want: m[2] || '', key: m[3] || '', link: undefined };
    if (m[2]) await this.find(sock);
    this.due();
  }
  // who waits for one like this: somebody it was not with lately, and of those the one who waits longest
  waiting(sock) {
    const now = Date.now(), { want, key, had } = sock.state;
    let first = null, rank;
    for (const s of this.sockets()) {
      const o = s.state;
      if (s.same(sock) || !s.open() || !o.waits) continue;
      if (now - s.seen() > QUIET_MS || now - o.at > WAIT_HOURS * 3600000) {
        s.state = { ...o, waits: false };
        s.close(1001, 'gone quiet');
      } else if (o.key === key && o.want !== want) {
        const r = [had.indexOf(o.id), o.since];
        if (!first || r[0] < rank[0] || (r[0] === rank[0] && r[1] < rank[1])) first = s, rank = r;
      }
    }
    return first;
  }
  async find(sock) {
    while (sock) {
      const first = this.waiting(sock);
      sock.state = { ...sock.state, waits: !first };
      if (!first) return;
      first.state = { ...first.state, waits: false };  // (nobody else takes them while the answer comes)
      const two = [first, sock], said = two.map(s => s.state.said);
      let r;
      try { r = await this.open(two.map(s => s.state.group)); } catch { r = { no: 509 }; }  // (Cloudflare's own no)
      // (who left meanwhile, or wants something else now, is out of it)
      const here = two.map((s, i) => s.open() && s.state.said === said[i]);
      if (r.no) {
        two.forEach((s, i) => { if (s.open() && (r.who ?? i) === i) no(s, r.no), here[i] = false; });
      } else if (here[0] && here[1]) {
        const ids = two.map(s => s.state.id), now = Date.now();
        return two.forEach((s, i) => {
          const o = s.state, id = ids[1 - i];
          s.state = { ...o, link: id, linked: now, met: o.met + 1, had: [...o.had.filter(h => h !== id), id].slice(-8) };
          s.send(`room ${r.room} ${o.said}`);
        });
      }
      sock = here[0] ? first : here[1] ? sock : null;  // (who is left looks on)
    }
  }
  // Two who were put together and do not play (they do when both say so) hold nobody up for long: when others wait for one of
  // them in vain, the
  // seeker is asked to leave (its program knows whether the player is joining just now), then, if that did not help,
  // the host. Both say hello again, and are given somebody else first
  due(called) {
    if (called) this.next = 0;
    const now = Date.now(), all = this.sockets().filter(s => s.open()), wait = new Map(), pairs = [];
    const by = new Map(all.map(s => [s.state.id, s]));
    let next = Infinity;
    for (const s of all) {
      const o = s.state;
      if (o.waits && now - s.seen() <= QUIET_MS) wait.set(o.key, (wait.get(o.key) || 0) + 1);
      if (!o.link) continue;
      const other = by.get(o.link), h = other?.state;
      if (h?.link !== o.id) {  // (who plays knows it: the other one's line here may just be broken)
        if (o.plays) continue;
        if (!o.alone) s.state = { ...o, alone: now };
        pairs.push([Math.max(o.linked + this.hold, (o.alone || now) + PART_MS), s, null]);
      } else if (o.want === 'seek' && !(o.plays && h.plays)) {
        pairs.push([o.told ? 0 : o.linked + this.hold * 2 ** Math.min(HOLD_DOUBLES, Math.max(0, Math.min(o.met, h.met) - 1)), s, other]);
      }
    }
    for (const [until, s, host] of pairs.sort((a, b) => a[0] - b[0])) {
      const { key, told } = s.state, n = wait.get(key);
      if (!n) continue;
      wait.set(key, n - 1);  // (one pair for each who waits)
      if (!host && until <= now) {
        s.state = { ...s.state, link: undefined };
        s.send('part');
      } else if (host && told && now - told >= PART_MS) {
        for (const o of [s, host]) {
          const { link, had } = o.state;
          o.state = { ...o.state, link: undefined, had: [...had.filter(id => id !== link), link].slice(-8) };
        }
        host.send('part');
      } else if ((host && told) || until > now) {
        next = Math.min(next, host && told ? told + PART_MS : until);
      } else {
        s.state = { ...s.state, told: now };
        s.send('part');
        next = Math.min(next, now + PART_MS);
      }
    }
    if (next === Infinity || (this.next > now && this.next <= next)) return;
    this.next = next;
    this.later(next - now);
  }
}

export class Room {
  spent = new Map();  // what each slot sent lately: coming back does not start it anew
  gone = { sent: 0, ran: 0 };  // what those who left had counted
  last = 0;           // the newest message
  // pace: tests, the room's times go by so many times faster
  constructor(sockets, pace = 1) { this.sockets = sockets; this.pace = pace; }
  members() { return this.sockets().filter(s => s.open() && s.state.slot !== undefined); }

  refuses() { if (this.members().length >= ROOM_MEMBERS) return 409; }
  enter(sock) {
    const others = this.members().filter(s => !s.same(sock)), taken = others.map(s => s.state.slot);
    let slot = 0;
    while (taken.includes(slot)) slot++;
    const b = random(6);
    b[0] = (b[0] & 0xFC) | 2;  // (one console's, not a maker's)
    sock.state = { slot, mac: hex(b), at: Date.now(), sent: 0, ran: 0, last: Date.now() };
    this.last = sock.state.at;
    sock.send(`you ${slot} ${sock.state.mac}`);
    for (const s of others) {
      sock.send(`in ${s.state.slot} ${s.state.mac}`);
      s.send(`in ${slot} ${sock.state.mac}`);
    }
  }

  message(sock, data) {
    const now = Date.now(), me = sock.state;
    if (me.slot === undefined) return;
    // counted whatever it is, and kept with the socket: a room that slept knows nothing else
    const ran = Math.min(Math.max(0, now - this.heard()), AWAKE_MS / this.pace);
    sock.state = { ...me, sent: me.sent + 1, ran: me.ran + ran, last: this.last = now };
    if (now - me.at > ROOM_HOURS * 3600000) return this.drop(sock, 1001, 'over');
    if (typeof data === 'string') return this.drop(sock, 1002, 'not understood');
    const d = new Uint8Array(data);
    let t = this.spent.get(me.slot);
    if (!t) this.spent.set(me.slot, t = { bytes: BYTES_BURST, frames: FRAMES_BURST, at: now });
    const s = Math.max(0, now - t.at) / 1000;
    t.at = now;
    t.bytes = Math.min(BYTES_BURST, t.bytes + s * BYTES_A_SECOND) - d.length;
    t.frames = Math.min(FRAMES_BURST, t.frames + s * FRAMES_A_SECOND) - 1;
    if (t.bytes < 0 || t.frames < 0) return this.drop(sock, 1008, 'too much');
    if (d.length > FRAME_MOST) return this.drop(sock, 1009, 'too big');
    const parts = [];
    for (let at = 0; at < d.length;) {
      const n = at + 4 <= d.length ? d[at + 2] | (d[at + 3] << 8) : -1;
      if (n < 0 || n > BODY_MOST || at + 4 + n > d.length) return this.drop(sock, 1002, 'not understood');
      d[at] = me.slot;
      parts.push([d[at + 1], at, at + 4 + n]);
      at += 4 + n;
    }
    for (const o of this.members()) {
      if (o.same(sock)) continue;
      const mine = parts.filter(p => p[0] >= 254 || p[0] === o.state.slot);
      if (mine.length === parts.length && parts.length) o.send(d);
      else for (const p of mine) o.send(d.slice(p[1], p[2]));
    }
  }

  drop(sock, code, why) {
    this.leave(sock);
    sock.close(code, why);
  }
  leave(sock) {  // (once: also called again when the socket closes)
    const { slot, sent, ran, at } = sock.state;
    if (slot === undefined) return;
    sock.state = { at };
    const others = this.members().filter(s => !s.same(sock)), heir = others[0];
    if (heir) heir.state = { ...heir.state, sent: heir.state.sent + sent, ran: heir.state.ran + ran };  // (kept there)
    else this.gone.sent += sent, this.gone.ran += ran;
    for (const s of others) s.send('out ' + slot);
  }
  heard() { return this.last ||= Math.max(0, ...this.members().map(s => s.state.last)); }
  // messages from its players so far, and how long it ran for them
  carried() {
    const all = [this.gone, ...this.members().map(s => s.state)], sum = k => all.reduce((n, s) => n + s[k], 0);
    return { sent: sum('sent'), seconds: sum('ran') * this.pace / 1000 };
  }
  // a share of the day is used up
  end(status) { for (const s of this.members()) this.leave(s), no(s, status); }
  // now and then: members whose line broke without a word, and a room where nothing goes on. How many are left
  sweep(now = Date.now()) {
    for (const s of this.members())
      if (now - s.seen() > QUIET_MS || now - s.state.at > ROOM_HOURS * 3600000) this.drop(s, 1001, 'gone quiet');
    if (now - this.heard() > ROOM_SILENT_MS / this.pace) for (const s of this.members()) this.drop(s, 1001, 'nothing goes on');
    return this.members().length;
  }
}

// The newest StreetPass message of each player. Of the player's secret only a hash is kept: enough to know them again
// when they replace or delete it, not enough to do that for them. exec(sql, ...values) returns the rows as an array.
export class Passes {
  constructor(exec) {
    this.exec = exec;
    exec(`CREATE TABLE IF NOT EXISTS pass (who TEXT PRIMARY KEY, mark TEXT NOT NULL, at INTEGER NOT NULL,
          body BLOB NOT NULL) WITHOUT ROWID`);
    exec('CREATE INDEX IF NOT EXISTS pass_at ON pass (at)');
    // what came today from each group of addresses. -1: from all; "fresh" of -2: which day; of -3: messages kept
    exec('CREATE TABLE IF NOT EXISTS came (grp INTEGER PRIMARY KEY, posts INTEGER NOT NULL, fresh INTEGER NOT NULL)');
  }
  came(grp) { return this.exec('SELECT posts, fresh FROM came WHERE grp = ?', grp)[0] || { posts: 0, fresh: 0 }; }
  add(grp, posts, fresh) {
    this.exec(`INSERT INTO came (grp, posts, fresh) VALUES (?, ?, ?) ON CONFLICT (grp) DO UPDATE SET
      posts = posts + excluded.posts, fresh = fresh + excluded.fresh`, grp, posts, fresh);
  }
  remove(where, ...v) {
    const n = this.exec(`DELETE FROM pass WHERE ${where} RETURNING 1 AS one`, ...v).length;
    if (n) this.add(-3, 0, -n);
  }

  // -> {status, body}
  async post(bytes, grp = 0, now = Date.now()) {
    const d = new Uint8Array(bytes), no = { status: 400 };
    if (d.length < 18 || d.length > PASS_POST_MOST || (d[0] !== 1 && d[0] !== 2)) return no;
    const text = new TextEncoder().encode('fuseport pass ');
    const who = hex(await sha256(new Uint8Array([...text, ...d.subarray(1, 17)])));
    if (d[0] === 2) {
      if (d.length !== 18) return no;
      this.remove('who = ?', who);
      return { status: 200, body: new Uint8Array([0]) };
    }
    const own = 18 + 8 * d[17];
    if (own > d.length || d.length - own > PASS_MOST) return no;
    const had = new Set();
    for (let i = 18; i < own; i += 8) had.add(hex(d.subarray(i, i + 8)));
    const body = d.slice(own);
    let mark;
    if (body.length) mark = hex((await sha256(new Uint8Array([...new TextEncoder().encode(who), ...body]))).subarray(0, 8));

    // (nothing below waits: two posts cannot come between each other)
    const day = Math.floor(now / 86400000);
    if (this.came(-2).fresh !== day) this.exec('DELETE FROM came WHERE grp > -3'), this.add(-2, 0, day);
    if (this.came(-1).posts >= PASS_A_DAY) return { status: 509 };
    const theirs = this.came(grp);
    if (theirs.posts >= PASS_PER_GROUP) return { status: 429 };
    const old = now - PASS_DAYS * 86400000;
    this.remove('who IN (SELECT who FROM pass WHERE at < ? LIMIT 100)', old);
    let fresh = 0;
    if (mark) {
      // the same message again soon: nothing to write (a day's writes are limited)
      const [before] = this.exec('SELECT mark, at FROM pass WHERE who = ?', who);
      // (made-up players of one address must not push out everybody else's)
      if (!before && theirs.fresh >= PASS_NEW_PER_GROUP) return { status: 429 };
      if (!before || before.mark !== mark || now - before.at > 86400000)
        this.exec('INSERT OR REPLACE INTO pass (who, mark, at, body) VALUES (?, ?, ?, ?)', who, mark, now, body);
      if (!before) {
        fresh = 1;
        this.add(-3, 0, 1);  // (counting them all each time would use up the day's reads)
        if (this.came(-3).fresh > PASS_KEPT) this.remove('who IN (SELECT who FROM pass WHERE who != ? ORDER BY at LIMIT 10)', who);
      }
    }
    this.add(-1, 1, 0), this.add(grp, 1, fresh);
    // five of the sixty newest that this player has not had: recent, and not the same five for everybody
    const newest = this.exec('SELECT who, mark FROM pass WHERE at >= ? ORDER BY at DESC LIMIT ?', old, had.size + 61)
      .filter(r => r.who !== who && !had.has(r.mark)).slice(0, 60);
    const give = [];
    while (give.length < PASS_GIVEN && newest.length)
      give.push(newest.splice(crypto.getRandomValues(new Uint32Array(1))[0] % newest.length, 1)[0]);
    const out = [give.length];
    for (const g of give) {
      const b = new Uint8Array(this.exec('SELECT body FROM pass WHERE who = ?', g.who)[0].body);
      for (let i = 0; i < 16; i += 2) out.push(parseInt(g.mark.slice(i, i + 2), 16));
      out.push(b.length & 255, b.length >> 8, ...b);
    }
    return { status: 200, body: new Uint8Array(out) };
  }
}

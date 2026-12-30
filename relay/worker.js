// The relay on Cloudflare Workers with Durable Objects (core.js does the work). README.md: how to put it online.
//   Lobby:  one for each game, where players wait. It sleeps while nothing happens, which costs nothing
//   Room:   one for each match, made near the players who play it
//   Passes: one for each game, its StreetPass messages
//   Day:    one for all: what the day's free share still allows, and the key that signs the rooms' ids
import { DurableObject } from 'cloudflare:workers';
import * as core from './core.js';

const answer = status => new Response(core.says[status], { status });
const gate = new core.Gate();  // (each of Cloudflare's machines counts for itself)
const today = env => env.DAY.get(env.DAY.idFromName('day'));
let key;  // (asked for once by each machine)

export default {
  async fetch(request, env) {
    const { kind, name, status } = core.route(new URL(request.url).pathname);
    if (status) return answer(status);
    const address = request.headers.get('CF-Connecting-IP') || '';
    if (!gate.allows(address)) return answer(429);
    if (kind === 'pass') {
      if (request.method !== 'POST') return answer(405);
      if (!(+request.headers.get('Content-Length') <= core.PASS_POST_MOST)) return answer(413);
    } else if ((request.headers.get('Upgrade') || '').toLowerCase() !== 'websocket') {
      return answer(426);
    }
    if (kind !== 'room' && !core.games(env.GAMES)(name, kind)) return answer(404);
    const place = { lobby: env.LOBBY, room: env.ROOM, pass: env.PASSES }[kind];
    try {
      key ||= await today(env).key();
      if (kind === 'room' && !await core.goodRoom(key, name)) return answer(403);
      // (what goes on from here has no address in it: only the group)
      const headers = kind === 'pass' ? {} : { Upgrade: 'websocket' };
      if (kind !== 'room') headers['X-Group'] = String(await core.group(address, key));
      const body = kind === 'pass' ? await request.arrayBuffer() : undefined;
      return await place.get(place.idFromName(name)).fetch('https://relay/', { method: request.method, headers, body });
    } catch (e) {  // (Cloudflare's own limit says so in words; else it is overloaded)
      return answer(/free tier|daily|limit/i.test(String(e?.message)) ? 509 : 503);
    }
  }
};

class Sock {
  constructor(ws, ctx) { this.ws = ws; this.ctx = ctx; }
  same(o) { return this.ws === o.ws; }
  open() { return this.ws.readyState === 1; }
  send(d) { try { this.ws.send(d); } catch { /* it is closing */ } }
  close(code, why) { try { this.ws.close(code, why); } catch { /* it is closed */ } }
  get state() { return this.ws.deserializeAttachment() || {}; }
  set state(s) { this.ws.serializeAttachment(s); }
  seen() { return Math.max(+(this.ctx.getWebSocketAutoResponseTimestamp(this.ws) || 0), this.state.at || 0); }
}

class Sockets extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    // answered without waking it up
    ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair('ping', 'pong'));
  }
  all() { return this.ctx.getWebSockets().map(ws => new Sock(ws, this.ctx)); }
  accept(enter) {
    const { 0: theirs, 1: ours } = new WebSocketPair();
    this.ctx.acceptWebSocket(ours);
    enter(new Sock(ours, this.ctx));
    return new Response(null, { status: 101, webSocket: theirs });
  }
}

export class Lobby extends Sockets {
  lobby = new core.Lobby(() => this.all(), groups => today(this.env).open(groups), ms => this.ctx.storage.setAlarm(Date.now() + ms),
    +this.env.HOLD_MS || undefined, (grp, seconds) => today(this.env).lobby(grp, seconds));  // (HOLD_MS: tests)
  async fetch(request) {
    const grp = +request.headers.get('X-Group');
    const no = this.lobby.refuses(grp) || await today(this.env).ask(grp) || this.lobby.refuses(grp);
    return no ? answer(no) : this.accept(s => this.lobby.enter(s, grp));
  }
  webSocketMessage(ws, data) { return this.lobby.message(new Sock(ws, this.ctx), data); }
  alarm() { this.lobby.due(true); }
  webSocketClose(ws) {
    const s = new Sock(ws, this.ctx);
    s.close(1000, '');
    return this.lobby.leave(s);
  }
  webSocketError(ws) { return this.lobby.leave(new Sock(ws, this.ctx)); }
}

export class Room extends Sockets {
  pace = +this.env.PACE || 1;  // (tests)
  room = new core.Room(() => this.all(), this.pace);
  async fetch() {
    if (!this.room.members().length && !await today(this.env).begin(this.ctx.id.name)) return answer(409);
    const no = this.room.refuses();
    if (no) return answer(no);
    if (!this.room.members().length) this.ctx.storage.setAlarm(Date.now() + core.REPORT_MS / this.pace);
    return this.accept(s => this.room.enter(s));
  }
  webSocketMessage(ws, data) {
    this.room.message(new Sock(ws, this.ctx), data);
    return this.over();
  }
  webSocketClose(ws) {
    const s = new Sock(ws, this.ctx);
    this.room.leave(s);
    s.close(1000, '');
    return this.over();
  }
  webSocketError(ws) {
    this.room.leave(new Sock(ws, this.ctx));
    return this.over();
  }
  // the last one left: nothing of a room stays
  ended = false;
  async over() {
    if (this.ended || this.room.members().length) return;
    this.ended = true;
    await this.ctx.storage.deleteAlarm();
    await today(this.env).report(this.ctx.id.name, this.room.carried(), true);
    await this.ctx.storage.deleteAll();
  }
  async alarm() {
    if (!this.room.sweep()) return this.over();
    let no = 509;
    try { no = await today(this.env).report(this.ctx.id.name, this.room.carried(), false); } catch { /* the day is over for all */ }
    if (!no) await this.ctx.storage.setAlarm(Date.now() + core.REPORT_MS / this.pace);
    else this.room.end(no), await this.over();
  }
}

export class Day extends DurableObject {
  day = new core.Day((sql, ...v) => this.ctx.storage.sql.exec(sql, ...v).toArray(),
    { messages: +this.env.MESSAGES_AS_ONE || undefined, share: +this.env.DAY_SHARE || undefined });
  key() { return this.day.key(); }
  ask(grp) { return this.day.ask(grp); }
  open(groups) { return this.day.open(groups); }
  lobby(grp, seconds) { return this.day.lobby(grp, seconds); }
  begin(id) { return this.day.begin(id); }
  report(id, carried, end) { return this.day.report(id, carried, end); }
}

export class Passes extends DurableObject {
  passes = new core.Passes((sql, ...v) => this.ctx.storage.sql.exec(sql, ...v).toArray());
  async fetch(request) {
    const r = await this.passes.post(await request.arrayBuffer(), +request.headers.get('X-Group'));
    return r.body ? new Response(r.body) : answer(r.status);
  }
}

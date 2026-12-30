# The relay

A small server for playing over the internet. It puts two waiting players together and passes their messages on, and it keeps StreetPass
messages for others. Players only connect outwards: nobody opens a port, types a code or learns another player's address. There is nothing
of the game in it.

It runs on **Cloudflare's free plan** (`worker.js`): it costs nothing, needs no computer of yours to stay on, and no home address shows
anywhere. The same relay also runs on any computer (`server.js`, further down). Neither needs anything but the files in this folder.

## Put it online (Windows, about 15 minutes, free)
**Only you can do these three things, because they are about your account:**
1. **Sign up** at https://dash.cloudflare.com/sign-up with an e-mail address and a password, and click the link in the e-mail Cloudflare
   sends. Free plan, no payment card: without one nothing can ever be charged. Players never see the e-mail address.
2. **Click *Allow*** in the browser when step B below opens it.
3. **Choose the public name.** The address will be `relay.<name>.workers.dev`, and `<name>` is **visible to everybody**. Use the project's
   name or a made-up word. No real name, nickname, or part of your e-mail address. (Cloudflare may suggest one of those: do not take it.)

**The rest a helper can do for you, on your PC** (never give anybody the password):

* **A.** Install Node.js from https://nodejs.org ("LTS", all defaults). Open the folder `relay` in the Explorer, click into its address line,
  type `cmd`, press Enter.
* **B.** Type `npx wrangler login`. "Ok to proceed?" - `y`. The browser opens: *Allow*. Close it when it says you may.
* **C.** Type `npx wrangler deploy`. If it asks "Would you like to register a workers.dev subdomain now?" - `y`, then the public name, then `y`.
  The last lines show the address.
* **D.** Open that address in the browser (a new name can take some minutes). It says **"The relay is running."**
* **E.** For everybody: make the file `relay/address.txt` with one line, the address with `wss://` in front (`wss://relay.<name>.workers.dev`),
  and build a release: every build script reads it. The file is the only place for it. Git ignores it, and `tools/audit.py` stops a commit
  with the address in it; whoever has a finished release can read it there. To try it first: enter the same address in the program's settings.
* If these commands ever ask for something that is not written here, use `npx wrangler@4` in place of `npx wrangler`: tried with 4.177.
* **F.** `npx wrangler logout` when done, if others use this PC.

**Without a command window**, all in the browser (it needs this folder in a GitHub repository of yours): dashboard, *Workers & Pages*,
*Create*, import a repository, choose it, set *Root directory* to `relay`, leave the deploy command at `npx wrangler deploy`. Change the public
name first: *Workers & Pages*, *Your subdomain*, *Change*. Each push then puts the new version online by itself. This lets Cloudflare read
that repository, and its page on GitHub may show Cloudflare's builds. The files cannot be pasted into the dashboard's editor: the relay
needs the storage set up by `wrangler.toml`. (The dashboard's words change; these steps were written from its documentation and not tried.)

* **A new version:** step C again. Matches that are running may end; StreetPass messages stay.
* **Switch it off:** `npx wrangler delete`. The StreetPass messages are deleted with it.
* **Who uses it how much:** dashboard, *Workers & Pages*, `relay`, *Metrics*: numbers only.
* **Leave the logs off** (*Observability*; `wrangler.toml` has it so): Cloudflare would else keep requests with players' addresses for days.
* A domain of your own is not needed, and its registration can show who you are.

## Who meets whom
In the lobby everybody says what they do: *host* (a room of the game is open) or *seek* (looking at the list of rooms), and of what kind: the
numbers by which the game itself tells its rooms apart. A host is only put together with a seeker of the same kind, whoever waits longest
first. Two hosts, two seekers, or a battle and a trade never meet, and who does neither holds nobody up. The program says it again on the
same line whenever it changes. Two who were put together stay so for as long as they like while nobody else waits. Else, if nobody joined within
45 seconds, they part, and each is given somebody it did not just have (the time doubles whenever the same players part again, up to 12
minutes, so that players who only look do not use up the day). Once both say that they play, nobody parts them. Whoever is
left alone (the other one's line ended, or it looks for somebody else) is free again after the same time.

## How much the free plan carries
Cloudflare's limits, read on 29 December 2026 ([Durable Objects](https://developers.cloudflare.com/durable-objects/platform/pricing/),
[Workers](https://developers.cloudflare.com/workers/platform/pricing/)), for all players together, each day until 0:00 UTC:

| Limit | What uses it |
|---|---|
| 100,000 requests to Durable Objects | 20 messages *to* the relay count as one (see below); what it sends out is free. Connecting two players: about 12 |
| 13,000 GB-s of running | a room counts as 128 MB: 28.9 hours of rooms. One where nobody says anything sleeps after 10 seconds, and is free like waiting for somebody. The lobby is counted the same way: awake for 10 seconds after somebody comes or changes their wish. Two who were put together count too while one looks at the list, also before anybody joins |
| 100,000 requests to Workers | one for each connection or StreetPass exchange, none for messages |
| 100,000 rows written, 5 million read, 5 GB kept | up to 8 written for a StreetPass exchange, about 15 for a match and 6 more every 5 minutes. Read: up to 331 for an exchange |

**Measured** in real battles between two copies: each sends about 4.4 messages a second and 270 to 970 bytes. The program now lets its signs of
life ride along with other messages, which makes that 2.6 (five minutes: 1562 from both). An hour of battle is so about 19,000 messages.

| Hours of battle a day, all pairs added up | |
|---|---|
| **What the relay allows itself** (it then takes no new matches) | **19** |
| Cloudflare's limits at 20 messages = one request | 28.9 (running time; the messages alone would last about 100) |
| Cloudflare's limits if each message counted as a whole request | 5 |

So for example 19 pairs who play an hour each. At battles of about 10 minutes that is a bit over 100 a day.

**Not certain:** Cloudflare writes that 20 messages count as one "for billing". It does not say in so many words that the free plan's daily limit
counts the same way. Its *Metrics* page always shows single messages, so a high number there means nothing by itself. If matches break off after
about 5 hours of battles in a day although the relay should go on, set `MESSAGES_AS_ONE = 1` in `wrangler.toml` and deploy: it then stops by
itself after about 3 hours, before anything breaks. The other way round, Cloudflare writes that an object that could sleep is not charged for
running, so the 28.9 hours may be more in truth: the relay counts a room until 10 seconds after each message.

**When the day is used up** the relay takes no new matches (at 60% of the requests or 67% of the running time), lets those that run go on, and
ends them only at 75% and 82%. The program is told so. StreetPass has a share of its own: 5,000 exchanges a day, enough for 200 players
all day long. At 0:00 UTC all begins anew. Nothing is ever charged. If it is too little: the paid plan (from 5 dollars a month; set a spending
notice), or `server.js`.

**One household** (more exactly: one of 4096 groups of addresses) gets 3 hours of play and 6,000 requests a day for new matches; one that runs goes
on until 4 hours. That is 18 battles of 10 minutes in a day. The time spent in the menus of a room together counts too: the two programs
talk all the while. A room where only one waits, or where nobody has joined the other's game yet, costs almost nothing; after 4 to 10 minutes
without a message it ends, and both programs look for somebody again by themselves. Whoever keeps the lobby awake uses up the same 3 hours.

**Somebody who wants to do harm** can still use up a day, for everybody. Worked out with the relay's own account of the day (3 rooms from each group):

| What they do | Groups of addresses it takes | New matches are refused after |
|---|---|---|
| keep rooms open and silent | about 40 | 1 hour |
| keep rooms awake with a message now and then | 5 (fewer when others play too) | 1.3 hours |
| send as much as the relay lets them | 7 | 0.8 hours |
| 100,000 plain requests to the address: the free plan counts even those that are refused | 1 | as fast as they send |

A home with IPv4 and IPv6 is two groups, a phone or a VPN one more: five are not many. Then nobody plays over the internet until 0:00 UTC; the
home network goes on.

## What it knows and keeps
* **Kept:** the newest StreetPass message of each player (at most 1100 bytes, as the game made it: the hero's name, look and team), when it
  came, and a hash of the player's secret number, to replace or delete it. Deleted after 60 days, when the player takes it back, or, beyond
  20,000 messages of one game, when it is the oldest.
* **Never kept, never logged by the relay:** addresses. They are counted in memory for an hour at most against floods. For the daily limits
  each is turned into one of 4096 group numbers, mixed with a secret of the relay; about a million addresses share one. With such a number it
  keeps how much was played and how often StreetPass was asked that day, and which rooms are open. StreetPass messages are not marked
  with it. These counts are deleted with the first player of the next day.
* What players in a match send is passed on and forgotten. The relay could read it (it is encrypted on the way to it and from it).
* While somebody waits with a private word, the word is kept with their connection.
* No player learns another's address. Each sees a random number for the other one.
* Cloudflare itself sees the addresses that connect, as with every site it carries.

## Limits (`core.js`, at the top)
Only this project's games: rooms for the US and the EUR version, one StreetPass table (`GAMES`; **when `game_tag()` in `services/uds.cpp` or
`kGame` in `streetpass.cpp` changes, change it here and deploy**). A room is for 2, 6 hours at most, and opens only with an id that the lobby gave out
less than a minute ago. A message has at most 4096 bytes, a WebSocket message 16384. A lobby takes 40 changes of mind at once
from one player, then one every 5 seconds. Each player in a room: 10 WebSocket messages and 16 KB a second for
long, 300 and 256 KB at once. One address: 40 connections or StreetPass exchanges a minute, 300 an hour. One group of addresses: 8
players in the lobby (those who play stay in it), 3 open rooms, 100 matches and 3 hours of play a day, 8 new StreetPass players a day. Whoever sends too much is disconnected. The
program signs in with "ping" every 20 seconds; after 70 without one the relay takes a player as gone. A room without any message ends after 4 minutes (looked at every 5).

## On your own computer or server
Node.js 22.13 or newer: `node server.js`. It listens on `127.0.0.1:24874` only; options are at the top of the file. It has no day's
share. The program connects to other computers only with encryption, so something in front has to do that and hand on to that port: a web server with a certificate (then
add `--proxy`, so that players are told apart), or a tunnel. With a server at home, its address is your home's: use a tunnel, or the way above.

## Tests
`node test.js` tests `server.js` on this computer. With `WRANGLER=<path of wrangler/bin/wrangler.js>` it also tests `worker.js` in Cloudflare's
own runtime, locally, without an account. Nothing goes online. The protocol is described at the top of `core.js`; raise `VERSION` there and the `/1/` in
`runtime/air_relay.cpp` together when old programs can no longer talk to it.

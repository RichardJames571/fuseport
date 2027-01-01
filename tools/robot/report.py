"""The one page: what failed, what nobody tried, and whether the build may go out."""
import hashlib
import html
import json
import os
import time

import plan

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
# what a build is made from: a change to any of it needs the robot again
SOURCES = ('patches', 'profiles', 'games', 'builder', 'scripts', 'relay', 'VERSION')
AREAS = {'menu': 'Our menu', 'effect': 'What a setting does', 'kept': 'Kept in the save', 'game': "The game's own pages",
         'menu-flash': 'No flash in our menu', 'game-flash': "No flash in the game's pages", 'run': 'The run itself'}


def stamp(root=ROOT):
    h = hashlib.sha256()
    for s in SOURCES:
        top = os.path.join(root, s)
        files = [top] if os.path.isfile(top) else sorted(os.path.join(d, f) for d, _, fs in os.walk(top) for f in fs)
        for p in files:
            rel = os.path.relpath(p, root).replace(os.sep, '/')
            if rel == 'relay/address.txt' or '__pycache__' in rel:
                continue
            with open(p, 'rb') as f:
                data = f.read()
            if b'\0' not in data:
                data = data.replace(b'\r\n', b'\n')  # (the same sum on a Windows copy)
            h.update(rel.encode() + b'\0' + hashlib.sha256(data).digest())
    return h.hexdigest()[:16]


def read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return [json.loads(l) for l in f if l.strip()]
    except OSError:
        return []


def accept(setup, item, why):
    with open(os.path.join(setup['home'], 'accepted.jsonl'), 'a', encoding='utf-8') as f:
        f.write(json.dumps(dict(item=item, why=why, at=int(time.time())), ensure_ascii=False) + '\n')


def judge(setup, of):
    results, listed = {}, set()
    for r in read(os.path.join(setup['home'], 'results.jsonl')):
        if r.get('stamp') != of:
            continue
        if 'inventory' in r:
            listed |= set(r['inventory'])
        else:
            results.setdefault(r['item'], {})[r['config']] = r  # (the latest one counts)
    accepted = {a['item']: a['why'] for a in read(os.path.join(setup['home'], 'accepted.jsonl'))}
    listed |= set(results)
    if listed:  # (also what no run has come to: the game's own pages)
        listed |= {plan.item_id('game', p[1]) for p in plan.GAME_PAGES}
    items = []
    for i in sorted(listed):
        got = results.get(i, {})
        need = plan.needed(i)
        # (a row that a version does not have, such as a language's: needed only where its list showed it)
        failed = {c: r['why'] for c, r in got.items() if r['status'] == 'fail'}
        untested = {c: got[c]['why'] if c in got else 'not tried' for c in need if c not in got or got[c]['status'] == 'untested'}
        state = 'fail' if failed else 'untested' if untested else 'pass'
        items.append(dict(item=i, state=state, passed=sum(r['status'] == 'pass' for r in got.values()), needed=len(need), failed=failed,
                          untested=untested, accepted=accepted.get(i) if state != 'pass' else None,
                          open=sorted(set(failed) | set(untested))))
    stop = [i for i in items if i['state'] != 'pass' and i['accepted'] is None]
    ok = bool(items) and not stop
    nf, nu = sum(i['state'] == 'fail' for i in stop), sum(i['state'] == 'untested' for i in stop)
    verdict = 'READY: everything passed or was accepted' if ok else 'BLOCKED: nothing was tried' if not items else \
        'BLOCKED: %d failed, %d not fully tested' % (nf, nu)
    return dict(ok=ok, verdict=verdict, stamp=of, version=setup.get('version', ''), at=int(time.time()),
                tried=sorted({c for g in results.values() for c in g}), items=items)


def allows(path, root=ROOT):
    try:
        with open(path, encoding='utf-8') as f:
            r = json.load(f)
    except (OSError, ValueError) as e:
        return False, 'no report of the test robot: %s' % e
    if r.get('stamp') != stamp(root):
        return False, 'the test robot tried another source than this one (report %s, here %s): run it again' % (r.get('stamp'), stamp(root))
    return bool(r.get('ok')), 'test robot: ' + str(r.get('verdict'))


def short(configs, most=4):
    """USA/English/30/keyboard, ... in few words"""
    c = sorted(configs)
    if len(c) == len(plan.ALL):
        return 'everywhere'
    for n, part in enumerate(('USA', 'EUR')):
        own = [x for x in plan.ALL if x.startswith(part)]
        if c == sorted(own):
            return 'the whole %s version' % part
    if c == sorted(plan.MAIN):
        return 'every version in English'
    words = [x.replace('/keyboard', ' keys').replace('/gamepad', ' pad').replace('/', ' ') for x in c]
    return ', '.join(words[:most]) + (' and %d more' % (len(words) - most) if len(words) > most else '')


def write(setup, of):
    state = judge(setup, of)
    with open(os.path.join(setup['home'], 'report.json'), 'w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    with open(os.path.join(setup['home'], 'report.html'), 'w', encoding='utf-8') as f:
        f.write(page(state))
    return state


def page(s):
    e = html.escape
    def name(i):
        area, pg, label = i['item'].split('|')
        return '<b>%s</b>%s<small>%s</small>' % (e(label or pg), ' on ' + e(pg) if label else '', e(AREAS.get(area, area)))
    def names(group):  # many rows with one reason, in few lines: by page
        pages = {}
        for i in group:
            area, pg, label = i['item'].split('|')
            pages.setdefault((area, pg if label else ''), []).append(label or pg)
        return '<br>'.join('<b>%s</b> %s' % (e(pg or AREAS.get(a, a)) + (' (what it does)' if a == 'effect' else ''), e(', '.join(l)))
                           for (a, pg), l in pages.items())
    def table(rows, head):
        return '<table><tr>%s</tr>%s</table>' % (''.join('<th>%s</th>' % h for h in head), ''.join(rows))
    fails = [i for i in s['items'] if i['state'] == 'fail' and i['accepted'] is None]
    holes = [i for i in s['items'] if i['state'] == 'untested' and i['accepted'] is None]
    taken = [i for i in s['items'] if i['accepted'] is not None]
    good = [i for i in s['items'] if i['state'] == 'pass']
    def why(d):
        groups = {}
        for c, w in d.items():
            groups.setdefault(w, []).append(c)
        return '<br>'.join('%s <small>%s</small>' % (e(w), e(short(c))) for w, c in sorted(groups.items(), key=lambda g: -len(g[1]))[:4])
    parts = []
    if fails:
        parts.append('<h2>Failed</h2>' + table(['<tr><td>%s</td><td>%s</td></tr>' % (name(i), why(i['failed'])) for i in fails], ('What', 'What happened')))
    tried = set(s['tried'])
    missing = [c for c in plan.ALL if c not in tried]
    if missing:
        parts.append('<h2>Versions nobody tried</h2><p>%s</p>' % e(short(missing, 16)))
    if holes:
        groups = {}
        for i in holes:
            d = {c: w for c, w in i['untested'].items() if c not in missing}
            if d:
                groups.setdefault(why(d), []).append(i)
        if groups:
            parts.append('<h2>Not fully tested</h2>' + table(
                ['<tr><td>%s</td><td>%s</td></tr>' % (names(g), w) for w, g in sorted(groups.items(), key=lambda g: -len(g[1]))], ('What', 'Why')))
    if taken:
        parts.append('<h2>Accepted as it is</h2>' + table(['<tr><td>%s</td><td>%s</td></tr>' % (name(i), e(i['accepted'])) for i in taken], ('What', 'Decision')))
    areas = {}
    for i in s['items']:
        a = areas.setdefault(i['item'].split('|')[0], [0, 0])
        a[0] += i['state'] == 'pass'
        a[1] += 1
    parts.append('<h2>Passed</h2>' + table(['<tr><td>%s</td><td>%d of %d</td></tr>' % (e(AREAS.get(a, a)), n, m) for a, (n, m) in areas.items()], ('Area', 'Passed')))
    return PAGE % dict(color='#1c7c3c' if s['ok'] else '#b3261e', verdict=e(s['verdict']), version=e(s['version'] or 'this build'),
                       when=time.strftime('%d %b %Y, %H:%M', time.localtime(s['at'])), stamp=e(s['stamp']), good=len(good), all=len(s['items']),
                       body=''.join(parts))


PAGE = '''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Test robot</title>
<style>
:root{color-scheme:light dark}
body{font:15px/1.45 system-ui,sans-serif;max-width:960px;margin:0 auto;padding:20px 16px}
.v{background:%(color)s;color:#fff;border-radius:10px;padding:16px 20px;font-size:22px;font-weight:600}
.v small{display:block;font-size:14px;font-weight:400;opacity:.9;margin-top:4px}
h2{font-size:17px;margin:26px 0 8px}
table{border-collapse:collapse;width:100%%}th{text-align:left;font-weight:600}
td,th{border-top:1px solid #8884;padding:7px 10px 7px 0;vertical-align:top;overflow-wrap:anywhere}td:first-child{width:42%%}
small{opacity:.7;margin-left:6px}
</style>
<div class="v">%(verdict)s<small>%(version)s, %(good)d of %(all)d checks passed, %(when)s, source %(stamp)s</small></div>
%(body)s
</html>
'''

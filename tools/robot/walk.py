"""One configuration, from the title to the last page: every row of the menu is reached with real presses, used, and its
result read back from the game."""
import glob
import importlib
import json
import os
import re
import shutil
import time

import judge
from judge import FAIL, PASS, UNTESTED, name_of
from plan import GAME_PAGES, REGIONS, config, item_id, items
from session import Session, Stopped

FIELD = 0x13           # the scene in which the player walks about
OUTSIDE = 'outside'    # the event of something that would have been opened


class Walk:
    def __init__(self, setup, region, language, fps, device, record, say=print, only=None):
        self.setup, self.region, self.language, self.fps, self.device = setup, region, language, fps, device
        self.config = config(region, language, fps, device)
        self.record_to, self.say, self.only = record, say, only
        self.title = REGIONS[region]
        self.s = None
        self.starts = 0
        self.done = {}
        self.listed = {}

    # ---- results
    def record(self, item, status, why):
        if item in self.done and self.done[item] == FAIL:
            return  # (a failure stays one, whatever was tried after it)
        self.done[item] = status
        self.record_to(dict(item=item, config=self.config, status=status, why=why))

    # ---- the game
    def start(self, fresh=True):
        self.starts += 1
        if self.starts > self.setup.get('starts', 12):
            raise Stopped('given up after %d starts' % (self.starts - 1))
        self.folder = os.path.join(self.setup['runs'], self.config.replace('/', '_') + '_%d' % self.starts)
        shutil.rmtree(self.folder, ignore_errors=True)
        saves = os.path.join(self.folder, 'save', self.title)
        os.makedirs(saves)
        if self.setup.get('save'):
            shutil.copytree(self.setup['save'], os.path.join(saves, 'savedata'))
        ini = dict(fps60=int(self.fps == 60), outlines=0, autosave=0, game_language=self.language, fullscreen=0, scale=1, msaa=1,
                   update_check=0, online=2, pass_online=2, home_network=2, relay='127.0.0.1:9', layout=1)  # (no relay there: nothing leaves this PC)
        ini.update(self.setup.get('settings', {}))
        with open(os.path.join(saves, 'settings.ini'), 'w', encoding='utf-8') as f:
            f.write(''.join('%s=%s\n' % kv for kv in ini.items()))
        for a, b in self.setup.get('links', {}).get(self.region, {}).items():  # (the game's files, as the program expects them)
            link(b, os.path.join(self.folder, a))
        steam = os.path.join(self.folder, 'steam', 'userdata', '1', 'config')
        os.makedirs(steam)
        env = dict(RECOMP_DETERMINISTIC='1', RECOMP_SPEED='400', RECOMP_NOAUDIO='1', RECOMP_NOFOCUS='1', RECOMP_NOINPUT='1',
                   RECOMP_SWKBD_TEXT='Hero', RECOMP_MENU_LOG='1', RECOMP_STEAM_DIR=os.path.join(self.folder, 'steam'),
                   RECOMP_HOME_IF='127.0.0.1')
        env.update(self.setup.get('env', {}))
        self.s = Session(self.setup['command'][self.region], self.folder, env, self.device, self.setup.get('patience', 40))
        if self.device == 'gamepad':
            self.s.send('KEY pad:xbox')
        self.to_field()
        self.s.send('ROBOT WATCH 1')

    def to_field(self, seconds=150):
        if self.setup.get('no_game'):  # (the robot's own tests: the menu alone)
            self.s.see()
            return
        end = time.monotonic() + seconds
        self.s.send('FF 4')
        f = {}
        while time.monotonic() < end:
            f = self.s.facts(60)
            if f['values'].get('scene') == FIELD and not f.get('blocked') and f.get('characters'):
                self.s.send('FF 0', 'WAIT 30')
                return
            self.s.send(*([] if f['values'].get('scene') == FIELD else ['A 6']), 'WAIT 40')
        raise Stopped('the field was not reached from the title (scene %s)' % f.get('values', {}).get('scene'))

    def again(self):
        if self.s:
            self.s.close()
        self.start()

    def ini(self):
        r = {}
        try:
            with open(os.path.join(self.folder, 'save', self.title, 'settings.ini'), encoding='utf-8') as f:
                for l in f:
                    if '=' in l and l[0] != '#':
                        k, v = l.rstrip('\r\n').split('=', 1)
                        r[k] = v
        except OSError:
            pass
        return r

    # ---- the menu, with presses only
    def closed(self):
        for _ in range(12):
            v = self.s.see()
            if v['question']:
                self.s.press('back')
            elif not v['open']:
                return v
            else:
                self.s.press('back')
        raise Stopped('the menu does not close')

    def choose(self, label):
        """moves the choice to that row; what the menu shows then"""
        v = self.s.see()
        for _ in range(3):
            rows = [r for r in v.get('rows', []) if r['kind'] in judge.CHOICES]
            want = [i for i, r in enumerate(rows) if r['label'] == label] or [i for i, r in enumerate(rows) if name_of(r['label']) == name_of(label)]
            at = [i for i, r in enumerate(rows) if r['row'] == v.get('at')]
            if not want or not at:
                return None
            by = want[0] - at[0]
            if not by:
                return v
            self.s.press(*(['down'] * by if by > 0 else ['up'] * -by))
            v = self.s.see()
        return None

    def go(self, way):
        """the page at the end of that way, from the closed menu"""
        self.closed()
        self.s.press('menu')
        v = self.s.see()
        if not v['open']:
            return None
        for label in way:
            if not self.choose(label):
                return None
            self.s.press('ok')
            v = self.s.see()
        return v

    def row(self, v, label):
        for r in (v or {}).get('rows', []):
            if r['label'] == label or name_of(r['label']) == name_of(label):
                return r
        return None

    def confirm(self, yes=True):
        """answers "Are you sure?"; False: it did not come up"""
        v = self.s.see()
        if v.get('page') != 'Are you sure?':
            return False
        if not self.choose('Confirm' if yes else 'Cancel'):
            return False
        self.s.press('ok')
        return True

    # ---- the tour
    def run(self):
        try:
            self.start()
        except Stopped as e:
            self.record(item_id('run', 'Start', 'The game starts and loads the save'), FAIL, str(e))
            self.finish()
            return
        self.record(item_id('run', 'Start', 'The game starts and loads the save'), PASS, 'in the field')
        if not self.setup.get('no_game'):
            code = {'English': 'en', 'French': 'fr', 'German': 'de', 'Italian': 'it', 'Spanish': 'es'}[self.language]
            got = self.s.see()['language']
            self.record(item_id('effect', 'Game', 'Language'), PASS if got == code else FAIL, 'the menu is in "%s" (%s wanted)' % (got, code))
        own = (self.inventory, self.pages, self.rows, self.cheats, self.gifts, self.kept, self.actions, self.game_pages, self.texts)
        for name, part in [(p.__name__, lambda w, p=p: p()) for p in own] + EXTRA_PARTS:
            if self.only and name not in self.only:
                continue
            try:
                part(self)
            except Stopped as e:
                self.stopped(name, e)
        self.finish()

    def stopped(self, doing, e):
        self.record(item_id('run', 'Stays open', doing), FAIL, '%s: %s' % (doing, e))
        try:
            self.again()
        except Stopped as e2:
            self.say('  %s' % e2)

    def finish(self):
        if self.s:
            self.s.close()
            self.s = None

    def each(self, todo, do):
        """do(x) for each; a stop of the game is that one's failure, and the rest goes on in a new start"""
        for name, x in todo:
            try:
                do(x)
            except Stopped as e:
                self.record(name, FAIL, str(e))
                self.again()

    def inventory(self):
        self.listing = self.s.list()
        self.listed = items(self.listing)
        self.ways = {e['page']: e['way'] for e in self.listing if e['ev'] == 'page'}
        self.record_to(dict(inventory=sorted(self.listed), config=self.config))
        for i, kind in self.listed.items():
            if kind == 'dead':
                self.record(i, FAIL, 'a row that looks like a choice but does nothing')

    def pages(self):
        """every page opens with presses and leads back; what opens and closes does not flash"""
        def one(page):
            self.closed()
            self.s.pause(20)
            self.s.see()
            n = len(self.s.events)
            way = self.ways[page]
            v = self.go(way)
            parent = [p for p, w in self.ways.items() if w == way[:-1]]
            if v is None or v.get('page') != page:
                self.record(item_id('menu', parent[0], way[-1]), FAIL, '"%s" was not reached from the list of pages' % page)
                return
            self.s.pause(20)  # (each picture stays longer than a flash does)
            self.s.press('back')
            back = self.s.see()
            ok = back.get('depth') == v['depth'] - 1
            self.s.pause(20)
            self.closed()
            self.s.pause(20)
            self.s.see()
            self.record(item_id('menu', parent[0], way[-1]), PASS if ok else FAIL, 'opens and leads back' if ok else 'Back did not lead back')
            self.record(item_id('menu-flash', page), *judge.flashes(self.s.events[n:], page))
        self.each([(item_id('menu', 'Menu', w[-1]), p) for p, w in self.ways.items() if w], one)

    def rows(self):
        """switches and values: they change with the presses a player would use, settings.ini has it, and they go back"""
        def one(e):
            name, known = item_id('menu', e['page'], e['label']), name_of(e['label'])
            if known == 'Game speed':
                self.s.send('SPEED 100')  # (the robot's own hurry left aside)
            self.closed()
            facts, shots = self.s.facts(), []
            if known in LOOKS and not self.setup.get('no_game'):
                shots = [self.shot('look_before'), self.shot('look_again')]
            if not self.go(self.ways[e['page']]) or not self.choose(e['label']):
                return self.record(name, FAIL, 'the row was not reached with presses')
            before, ini = self.row(self.s.see(), e['label']), self.ini()
            if name_of(e['label']) in NOT_HERE:
                return self.record(name, UNTESTED, NOT_HERE[name_of(e['label'])])
            seen = [before['value']]
            # one step and back again; a value that ends (the volume at 100%) may only go the other way
            on, back = 'right', 'left'
            for on, back in (('right', 'left'), ('left', 'right')):
                self.s.press(on)
                r = self.row(self.s.see(), e['label'])
                if r is None:
                    return self.record(name, FAIL, 'the row went away when it was changed')
                if r['value'] != seen[0]:
                    break
            self.s.press(back)
            r = self.row(self.s.see(), e['label'])
            returns = r is not None and r['value'] == seen[0]
            for _ in range(1 if e['kind'] == 'switch' else 12):
                self.s.press(on)
                r = self.row(self.s.see(), e['label'])
                if r is None:
                    return self.record(name, FAIL, 'the row went away when it was changed')
                seen.append(r['value'])
                if r['value'] in (seen[0], seen[-2]):
                    break
            status, why = judge.stepped(seen)
            if status == PASS and not returns and e['page'] != 'Edit characters':
                status, why = FAIL, 'a step and a step back do not lead to "%s" again' % seen[0]
            if status == PASS and seen[-1] == seen[0]:
                self.s.press(on)
                self.s.see()
            now = self.ini()
            if status == PASS and e['page'] not in ('Cheats', 'Edit characters') and now == ini:
                status, why = FAIL, 'changes on the page, but settings.ini stays the same'
            if status == PASS and e['page'] not in ('Edit characters', 'Keys and buttons'):
                self.record(item_id('effect', e['page'], e['label']), *self.effect(e, facts, shots))
                self.go(self.ways[e['page']])
                self.choose(e['label'])
            # back to where it was, or near it (a value's steps may pass it by)
            for _ in range(len(seen) + 2):
                r = self.row(self.s.see(), e['label'])
                if not r or r['value'] == seen[0]:
                    break
                self.s.press(back)
            if known == 'Game speed':
                self.s.send('SPEED 400')
            self.record(name, status, why)
        cheats = {c['label'] for c in self.s.facts().get('cheats', [])}
        self.each([(item_id('menu', e['page'], e['label']), e) for e in self.listing
                   if e['ev'] == 'item' and e['kind'] in ('switch', 'value') and e['label'] not in cheats], one)

    def effect(self, e, before, shots):
        """what a setting does, seen where it is used: in the game's memory, in the program, or in the picture"""
        known = name_of(e['label'])
        if self.setup.get('no_game') or not (known in EFFECTS or known in LOOKS or known == 'Language'):
            return UNTESTED, 'it changes and is kept, but the robot has no check yet of what it does'
        if known == 'Language':
            return PASS, 'each language is started and seen'
        self.closed()
        self.s.pause(20)
        after = self.s.facts()
        if known in EFFECTS:
            return EFFECTS[known](self.ini(), before, after)
        return judge.looks(shots[0], shots[1], self.shot('look_after_' + re.sub(r'\W+', '_', known)), LOOKS[known])

    def cheats(self):
        """each cheat of the profile: its values are set wrong first, then it is used from the page and has to put them right"""
        if 'Cheats' not in self.ways:
            return
        def one(c):
            name, label = item_id('menu', 'Cheats', c['label']), c['label']
            if c['switch']:
                return self.cheat_switch(name, c)
            self.closed()
            self.s.read()
            self.s.send('ROBOT SPOIL ' + label)
            spoilt = self.s.wait(lambda e: e.get('ev') == 'spoilt', what='the values')['values']
            if not self.go(self.ways['Cheats']) or not self.choose(label):
                return self.record(name, FAIL, 'the row was not reached with presses')
            self.s.press('ok')
            v = self.s.see()
            self.closed()
            self.s.pause(10)
            f = [x for x in self.s.facts()['cheats'] if x['label'] == label][0]
            if not v['message'] or 'done' not in english(v['message'], self.language):
                return self.record(name, FAIL, 'the menu says "%s"' % v['message'])
            self.record(name, *judge.cheat_gives(spoilt, f))
        self.each([(item_id('menu', 'Cheats', c['label']), c) for c in self.s.facts()['cheats']], one)

    def cheat_switch(self, name, c):
        label = c['label']
        if not self.go(self.ways['Cheats']) or not self.choose(label):
            return self.record(name, FAIL, 'the row was not reached with presses')
        self.s.press('ok')
        self.s.see()
        on = [x for x in self.s.facts()['cheats'] if x['label'] == label][0]
        if on['on'] == c['on']:
            return self.record(name, FAIL, 'the switch does not change')
        self.closed()
        if on['on'] and on['writes']:
            self.s.read()
            self.s.send('ROBOT SPOIL ' + label)
            spoilt = self.s.wait(lambda e: e.get('ev') == 'spoilt', what='the values')['values']
            self.s.pause(10)
            f = [x for x in self.s.facts()['cheats'] if x['label'] == label][0]
            result = judge.cheat_gives(spoilt, f)
            if result[1] == 'it does nothing in this place':
                result = UNTESTED, 'switches, but it only works in a battle, which the robot has not tried'
        else:
            result = UNTESTED, 'switches, but what it changes was not seen'
        self.go(self.ways['Cheats'])
        self.choose(label)
        self.s.press('ok')
        self.s.see()
        self.record(name, *result)

    def gifts(self):
        """the gifts that go through the game's own functions, by its own records before and after"""
        rows = [e for e in self.listing if e['ev'] == 'item' and e['kind'] == 'action' and
                (e['page'], e['label']) in (('Cheats', 'Recruit every character'), ('Cheats', 'Highest level for all allies'),
                                            ('Cheats', 'All clothes'), ('Cheats', 'All seven Dragon Balls'), ('Game', 'QR code and bonus rewards'))]
        def one(e):
            name = item_id('menu', e['page'], e['label'])
            before = self.s.facts()
            if not self.go(self.ways[e['page']]) or not self.choose(e['label']):
                return self.record(name, FAIL, 'the row was not reached with presses')
            self.s.press('ok')
            self.confirm()
            self.closed()
            end = time.monotonic() + 30
            notice = ''
            while time.monotonic() < end and not notice:
                self.s.pause(20)
                notice = self.s.see()['notice']
            self.s.pause(90)
            if not notice:
                return self.record(name, FAIL, 'nothing was said when it was done')
            self.record(name, *judge.gift(e['label'], before, self.s.facts()))
        self.each([(item_id('menu', e['page'], e['label']), e) for e in rows], one)

    def kept(self):
        """the game's own save keeps what the cheats gave: saved, started again, read again"""
        if self.setup.get('no_game'):
            return
        before = self.s.facts()
        name = item_id('run', 'Save', 'What the cheats gave is in the save')
        self.s.send('QUICKSAVE', 'WAIT 240')
        if not self.restart():
            return self.record(name, FAIL, 'the game did not start again')
        after = self.s.facts()
        bad = []
        for c in before['cheats']:
            if c['switch'] or not any(w['readable'] and w['when'] for w in c['writes']):
                continue
            status, why = judge.values_kept(before, after, c['label'])
            self.record(item_id('kept', 'Cheats', c['label']), status, why)
        for k in ('allies', 'lowest', 'dragon_balls'):
            if before.get(k) != after.get(k):
                bad.append('%s %s, then %s' % (k.replace('_', ' '), before.get(k), after.get(k)))
        self.record(name, FAIL if bad else PASS, '; '.join(bad) or 'allies, levels and Dragon Balls are as before')

    def restart(self):
        """Restart game from the menu, as a player does it, to the field"""
        if not self.go([]) or not self.choose('Restart game'):
            return False
        self.s.press('ok')
        n = len(self.s.events)
        if not self.confirm():
            return False
        self.s.wait(lambda e: e.get('ev') == 'restart', what='the restart') if not any(e['ev'] == 'restart' for e in self.s.events[n:]) else None
        time.sleep(1)
        if self.device == 'gamepad':
            self.s.send('KEY pad:xbox')
        self.to_field()
        self.s.send('ROBOT WATCH 1')
        return True

    # ---- the rows that do one thing
    def actions(self):
        known = {k: f for k, f in ACTIONS.items()}
        todo = []
        for e in self.listing:
            if e['ev'] != 'item' or e['kind'] != 'action':
                continue
            i = item_id('menu', e['page'], e['label'])
            if i in self.done:
                continue
            f = known.get((e['page'], name_of(e['label'])))
            if e['page'] == 'Keys and buttons' and not f:
                f = rebind
            if not f:
                self.record(i, UNTESTED, 'the robot has no check for this row yet')
                continue
            todo.append((i, (f, e)))
        todo.sort(key=lambda t: t[1][0] in LAST)
        def one(x):
            f, e = x
            self.record(item_id('menu', e['page'], e['label']), *f(self, e))
        self.each(todo, one)

    def use(self, e):
        """presses that row; what the menu shows then (None: not reached)"""
        if not self.go(self.ways[e['page']]) or not self.choose(e['label']):
            return None
        self.s.press('ok')
        return self.s.see()

    # ---- the game's own pages
    def game_pages(self):
        if self.setup.get('no_game'):
            return
        def one(p):
            number, page, layout = p
            name = item_id('game', page)
            self.closed()
            self.s.read()
            n = len(self.s.events)
            self.s.send('ROBOT OPEN %d' % number)
            if not self.s.wait(lambda e: e.get('ev') == 'jump', 20, 'the page')['done']:
                return self.record(name, UNTESTED, 'this version has no way for the robot to open it')
            self.s.pause(260)
            self.s.see()
            came = [e['file'] for e in self.s.events[n:] if e.get('ev') == 'layout']
            if not any(layout in f for f in came):
                self.record(name, FAIL, 'its page did not come up (%s)' % (', '.join(came[-4:]) or 'nothing was loaded'))
                return self.again()
            self.shot('game_' + page.replace(' ', '_'))
            # back to the field as a player gets there
            for _ in range(12):
                self.s.send('B 6', 'WAIT 90')
                f = self.s.facts()
                if f['values'].get('scene') == FIELD and not any(f['values'].get(k) for k in BUSY):
                    break
            else:
                self.record(name, FAIL, 'B does not lead back to the field')
                return self.again()
            self.record(name, PASS, 'opens and leads back')
            self.record(item_id('game-flash', page), *judge.flashes(self.s.events[n:], page))
        self.each([(item_id('game', p[1]), p) for p in GAME_PAGES], one)

    def shot(self, name):
        """the whole window as a file of that name (None: no picture came)"""
        self.s.send('WINSHOT', 'WAIT 4')
        self.s.see()
        new = [p for p in glob.glob(os.path.join(self.folder, 'window_*.ppm'))]
        if new:
            os.replace(max(new, key=os.path.getmtime), os.path.join(self.folder, name + '.ppm'))
            return os.path.join(self.folder, name + '.ppm')

    def texts(self):
        """no text of our menu is cut off, in this language"""
        bad = set()
        for p in glob.glob(os.path.join(self.folder, '**', 'log*.txt'), recursive=True) + [os.path.join(self.folder, 'console.txt')]:
            try:
                with open(p, encoding='utf-8', errors='replace') as f:
                    bad |= {m.group(1) for m in (re.search(r'\[menu\] does not fit \([^)]*\): (.*)', l) for l in f) if m}
            except OSError:
                pass
        self.record(item_id('run', 'Texts', 'Every text of the menu fits'), FAIL if bad else PASS,
                    'cut off: ' + '; '.join(sorted(bad)[:5]) if bad else 'nothing cut off')


# what cannot be tried in a window that never takes the focus
NOT_HERE = {'Fullscreen': 'the robot\'s window never takes the screen, so this needs a look by hand'}
BUSY = ('tedit', 'gasha', 'chg', 'shop', 'loc', 'bonus', 'tips', 'mproom', 'wroom')


def sees(key, want):
    """the game's own rules read a value of the profile: it has to be what settings.ini says"""
    def check(ini, before, after):
        got = after['values'].get(key)
        return (PASS if got == want(ini) else FAIL), 'the game sees %s (%s wanted)' % (got, want(ini))
    return check


def works(key, want):
    def check(ini, before, after):
        got = after['works'].get(key)
        return (PASS if got == want(ini) else FAIL), 'in use: %s (%s wanted)' % (got, want(ini))
    return check


def moves(part):
    """a part of the 3DS clock: it is another one now"""
    def check(ini, before, after):
        b, a = before['works']['clock'].split()[part], after['works']['clock'].split()[part]
        return (PASS if a != b else FAIL), 'the clock went from %s to %s' % (b, a)
    return check


# what a setting does, asked where it is used; (settings.ini, facts before, facts after) -> (result, why)
EFFECTS = {
    '# frames per second': sees('fps60', lambda i: int(i['fps60'])),
    'Outlines': sees('outl', lambda i: int(i['outlines'])),
    'Flight speed': sees('flight', lambda i: {'100': 0, '150': 1, '200': 2}[i['flight_speed']]),
    'Volume': works('Volume', lambda i: int(i['volume'])),
    'Game speed': works('Game speed', lambda i: int(i['speed'])),
    'Texture pack': works('Texture pack', lambda i: int(i['texture_pack'])),
    'Button prompts': lambda i, b, a: works('Button prompts', lambda i: ['', 'xbox', 'playstation', 'nintendo', 'keyboard'][int(i['pad_prompts'])])(i, b, a)
    if int(i['pad_prompts']) else (UNTESTED, 'Auto was the last one tried'),
    'Resolution': lambda i, b, a: works('Resolution', lambda i: int(i['scale']))(i, b, a) if int(i['scale']) else (UNTESTED, 'Auto was the last one tried'),
    'Year': moves(0), 'Month': moves(1), 'Day': moves(2), 'Hour': moves(3), 'Minute': moves(4),
}
# settings whose work is in the picture: the part of the window to look at (left, top, right, bottom)
ALL_OF_IT = (0, 0, 1, 1)
LOOKS = {'Widescreen': ALL_OF_IT, 'Sharp menus and textures': ALL_OF_IT, 'Screen layout': ALL_OF_IT, 'Show frame rate': (0, 0, 0.16, 0.1)}
DONE = {'French': 'fait', 'German': 'erledigt', 'Italian': 'fatto', 'Spanish': 'hecho'}


def english(message, language):
    m = message.lower()
    return 'done' if DONE.get(language, 'done') in m else m


def link(target, path):
    """a folder of the game's files in the run's folder, without copying them"""
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    if os.path.isdir(target):
        if os.name == 'nt':
            import _winapi
            _winapi.CreateJunction(os.path.abspath(target), path)
        else:
            os.symlink(os.path.abspath(target), path)
    else:
        try:
            os.link(target, path)
        except OSError:
            shutil.copy2(target, path)


# ---- the rows that do one thing: each returns (result, why)
def said(w, e, text):
    v = w.use(e)
    if v is None:
        return FAIL, 'the row was not reached with presses'
    return (PASS if text in v['message'] or w.language != 'English' and v['message'] else FAIL), 'the menu says "%s"' % v['message']


def backups(w):
    return set(os.listdir(p)) if os.path.isdir(p := os.path.join(w.folder, 'save', w.title, 'backups')) else set()


def resume(w, e):
    v = w.use(e)
    return (PASS, 'the menu closes') if v and not v['open'] else (FAIL, 'the menu stays open')


def back_up(w, e):
    had = backups(w)
    r = said(w, e, 'Backed up')
    return r if r[0] != PASS else (PASS, 'a copy more in the folder') if backups(w) - had else (FAIL, 'it says so, but no copy is there')


def opens_outside(w, e):
    w.s.read()
    n = len(w.s.events)
    if w.use(e) is None:
        return FAIL, 'the row was not reached with presses'
    got = [x for x in w.s.events[n:] if x['ev'] == OUTSIDE]
    return (PASS, 'opens the %s' % got[0]['what']) if got else (FAIL, 'nothing was opened')


def report_text(w, e):
    w.s.read()
    n = len(w.s.events)
    if w.use(e) is None:
        return FAIL, 'the row was not reached with presses'
    got = [x for x in w.s.events[n:] if x['ev'] == OUTSIDE and x['what'] == 'clipboard']
    if not got or len(got[0]['detail']) < 40:
        return FAIL, 'nothing was copied'
    private = [p for p in (os.path.expanduser('~'), os.environ.get('USERNAME', ''), os.environ.get('USER', '')) if len(p) > 3 and p.lower() in got[0]['detail'].lower()]
    return (FAIL, 'the text has the user\'s name or folder in it') if private else (PASS, 'copied, without a name or folder in it')


def quits(w, e):
    if w.use(e) is None or not w.confirm():
        return FAIL, 'it was not asked "Are you sure?"'
    try:
        code = w.s.process.wait(30)
    except Exception:
        return FAIL, 'the game stays open'
    w.again()
    return (PASS, 'the game closes') if code == 0 else (FAIL, 'the game closes with error %s' % code)


def restarts(w, e):
    if w.use(e) is None or not w.confirm(False):
        return FAIL, 'it was not asked "Are you sure?"'
    if w.setup.get('no_game'):
        return PASS, 'asks first'
    return (PASS, 'asks first, then starts again') if w.restart() else (FAIL, 'did not start again')


def deletes_save(w, e):
    had, save = backups(w), os.path.join(w.folder, 'save', w.title, 'savedata')
    if w.use(e) is None or not w.confirm():
        return FAIL, 'it was not asked "Are you sure?"'
    w.s.wait(lambda x: x['ev'] == 'restart', what='the restart')
    time.sleep(2)
    gone = not os.path.isdir(save) or not any(f for _, _, fs in os.walk(save) for f in fs)
    copy = backups(w) - had
    w.again()
    return (PASS, 'the save is gone, its copy is there') if gone and copy else (FAIL, 'save gone: %s, copy made: %s' % (gone, bool(copy)))


def connects(w, e):  # (the clipboard is empty for the robot)
    v = w.use(e)
    if not v or not v['message']:
        return FAIL, 'nothing was said'
    return UNTESTED, 'without an address it says "%s"; a real online storage was not tried' % v['message']


def day_ahead(w, e):
    was = int(w.ini().get('clock_offset', 0))
    if w.use(e) is None:
        return FAIL, 'the row was not reached with presses'
    now = int(w.ini().get('clock_offset', 0))
    return (PASS, 'the clock is a day ahead') if now - was == 86400 else (FAIL, 'the clock moved by %d s' % (now - was))


def clock_back(w, e):
    w.use(dict(e, label='Skip ahead one day'))
    if w.use(e) is None:
        return FAIL, 'the row was not reached with presses'
    now = int(w.ini().get('clock_offset', 0))
    return (PASS, 'the clock follows the computer again') if not now else (FAIL, 'the clock is still %d s off' % now)


def texts_file(w, e):
    r = said(w, e, 'Saved as')
    there = glob.glob(os.path.join(w.folder, 'save', '**', 'game texts.txt'), recursive=True)
    return r if r[0] != PASS else (PASS, 'the file is there') if there and os.path.getsize(there[0]) > 1000 else (FAIL, 'it says so, but there is no file')


def looks_for_mods(w, e):
    d = os.path.join(w.folder, 'save', w.title, 'mods', 'robot %d' % len(w.s.events))
    os.makedirs(d)
    with open(os.path.join(d, 'text.txt'), 'w') as f:
        f.write('Robot text one => Robot text two\n')
    return said(w, e, '1 new')


def rebind(w, e):
    def caps():
        return w.ini().get('binds', '')
    was = caps()
    v = w.use(e)
    if v is None or not v['waits']:
        return FAIL, 'it does not wait for a key'
    w.s.send('KEY ' + ('F8' if w.device == 'keyboard' else 'btn:paddle1'))
    w.s.see()
    now = caps()
    d = w.go(w.ways[e['page']])
    if d and w.choose('Back to the defaults'):
        w.s.press('ok')
        w.s.see()
    if now == was:
        return FAIL, 'the new key was not taken'
    return (PASS, 'takes a new key, and the default again') if caps() == was or not caps() else (FAIL, 'the default did not come back')


ACTIONS = {
    ('Menu', 'Resume'): resume,
    ('Menu', 'Restart game'): restarts,
    ('Menu', 'Quit'): quits,
    ('Game', 'Add to Steam'): lambda w, e: said(w, e, 'Added'),
    ('Saves', 'Back up now'): back_up,
    ('Saves', 'Show the folder'): opens_outside,
    ('Saves', 'Delete save'): deletes_save,
    ('Cloud saves', 'Connect'): connects,
    ('Cheats', 'Skip ahead one day'): day_ahead,
    ('Cheats', "Use the computer's clock"): clock_back,
    ('Clock', 'Skip ahead one day'): day_ahead,
    ('Clock', "Use the computer's clock"): clock_back,
    ('Mods', 'Show the mods folder'): opens_outside,
    ('Mods', 'Look for new mods'): looks_for_mods,
    ('Mods', "Save the game's texts to a file"): texts_file,
    ('Profiles', 'Show the profiles folder'): opens_outside,
    ('Advanced', 'Copy info for a report'): report_text,
}
LAST = (restarts, deletes_save, quits)

# Further parts, each in a file of its own (part_<name>.py): PARTS = [(name, function of the walk)] run after the ones
# above, and ACTIONS, EFFECTS, LOOKS as here, for the rows of their pages.
EXTRA_PARTS = []
for _f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'part_*.py'))):
    _m = importlib.import_module(os.path.basename(_f)[:-3])
    EXTRA_PARTS += getattr(_m, 'PARTS', [])
    for _t, _n in ((ACTIONS, 'ACTIONS'), (EFFECTS, 'EFFECTS'), (LOOKS, 'LOOKS')):
        _t.update(getattr(_m, _n, {}))

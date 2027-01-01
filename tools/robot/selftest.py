#!/usr/bin/env python3
"""The robot's own rules, without a game: what passes, what fails, and above all what must not let a release through."""
import json
import os
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import judge, plan, report  # noqa: E401,E402

fails = checks = 0


def check(ok, what):
    global fails, checks
    checks += 1
    if not ok:
        fails += 1
        print('FAILED: ' + what)


def cheat(**w):
    return dict(writes=[dict(dict(value='energy', readable=True, when=True, want=99), **w)])


check(judge.cheat_gives(1, cheat(**{'is': 99}))[0] == 'pass', 'a cheat that puts its value right')
check(judge.cheat_gives(1, cheat(**{'is': 49}))[0] == 'fail', 'a cheat whose value stays wrong')
check(judge.cheat_gives(1, cheat(**{'is': 0, 'readable': False}))[0] == 'fail', 'a value that is not where the cheat looks (#18)')
check(judge.cheat_gives(0, cheat(**{'is': 99}))[0] == 'untested', 'a value that was right before the cheat')
check(judge.stepped(['Off', 'Off'])[0] == 'fail', 'a switch that stays')
check(judge.flashes([dict(ev='flash', percent=90, pictures=2, light=True, **{'from': 5})], 'Saves')[0] == 'fail', 'a flash')
check(judge.name_of('Load quick save 3…') == judge.name_of('Load quick save 1…'), 'names without their numbers')

with tempfile.TemporaryDirectory() as d:
    def ppm(name, n):
        p = os.path.join(d, name)
        with open(p, 'wb') as f:
            f.write(b'P6\n30 30\n255\n' + b'\xff' * (n * 3) + b'\0' * ((900 - n) * 3))
        return p
    a, b = ppm('a', 0), ppm('b', 400)
    check(judge.looks(a, a, b, (0, 0, 1, 1))[0] == 'pass', 'a setting that changes the picture')
    check(judge.looks(a, a, a, (0, 0, 1, 1))[0] == 'fail', 'a setting that changes nothing')
    check(judge.looks(a, b, a, (0, 0, 1, 1))[0] == 'untested', 'a picture that moves by itself')

    setup = dict(home=d)
    plan.GAME_PAGES.clear()
    item = plan.item_id('menu', 'Cheats', 'Fill all Energy')
    path = os.path.join(d, 'results.jsonl')

    def results(status, configs, of):
        with open(path, 'a') as f:
            for c in configs:
                f.write(json.dumps(dict(item=item, config=c, status=status, why='', stamp=of)) + '\n')
    now = report.stamp()
    check(not report.write(setup, now)['ok'], 'nothing tried')
    results('pass', plan.MAIN, now)
    check(not report.write(setup, now)['ok'], 'a cheat that was not tried in every language (#18)')
    results('pass', plan.ALL, 'an older source')
    check(not report.write(setup, now)['ok'], 'results of another source')
    results('pass', plan.ALL, now)
    check(report.write(setup, now)['ok'], 'everything passed')
    file = os.path.join(d, 'report.json')
    check(report.allows(file)[0], 'the release goes out')
    with open(path, 'a') as f:
        f.write(json.dumps(dict(inventory=[plan.item_id('menu', 'Game', 'Something new')], config=plan.ALL[0], stamp=now)) + '\n')
    check(not report.write(setup, now)['ok'] and not report.allows(file)[0], 'a new row that nobody tried')
    report.accept(setup, plan.item_id('menu', 'Game', 'Something new'), 'later')
    check(report.write(setup, now)['ok'], 'the owner accepted it')
    results('fail', plan.ALL[:1], now)
    check(not report.write(setup, now)['ok'], 'a failure after a pass')
    state = json.load(open(file))
    json.dump(dict(state, ok=True, stamp='0'), open(file, 'w'))
    check(not report.allows(file)[0], 'a report of another source')
    check(not report.allows(os.path.join(d, 'none'))[0], 'no report')
print('%d checks, %d failed' % (checks, fails))
sys.exit(fails != 0)

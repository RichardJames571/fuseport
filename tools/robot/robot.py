#!/usr/bin/env python3
"""The test robot: plays through every menu, cheat and setting of a build and says whether it may be released.

  robot.py run <setup.json> [--only USA/English/30/keyboard ...] [--parts cheats,rows ...] [--jobs N] [--all]
                              tries what has not passed yet for this build (--all: everything again)
  robot.py report <setup.json>                 writes report.html and report.json again from the results so far
  robot.py accept <setup.json> <item> <why>    the owner has decided to release with that one as it is
  robot.py check <report.json>                 exit code 0 only if that report allows this source to be released
  robot.py stamp                               the sum of the source in this repository that a report is for

setup.json is a file of the tester's own, never in the repository (see docs/test-robot.md).
"""
import argparse
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan    # noqa: E402
import report  # noqa: E402
from walk import Walk  # noqa: E402


def load(path):
    with open(path, encoding='utf-8') as f:
        s = json.load(f)
    s['home'] = os.path.dirname(os.path.abspath(path))
    s['runs'] = os.path.join(s['home'], 'runs')
    os.makedirs(s['runs'], exist_ok=True)
    return s


def run(setup, only, parts, jobs, everything):
    stamp = setup.get('stamp') or report.stamp()
    lock = threading.Lock()
    path = os.path.join(setup['home'], 'results.jsonl')

    def record(r):
        r.update(stamp=stamp, at=int(time.time()))
        with lock, open(path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
            if 'item' in r:
                print('%-8s %-28s %s: %s' % (r['status'].upper(), r['config'], r['item'], r['why'][:150]), flush=True)

    configs = [c for c in plan.ALL if c.split('/')[0] in setup['command'] and (not only or any(c.startswith(o) for o in only))]
    if not everything and not parts:
        state = report.judge(setup, stamp)
        configs = [c for c in configs if any(c in i['open'] for i in state['items'])] or ([] if state['items'] else configs)
    print('%d versions to try, %d at a time' % (len(configs), jobs), flush=True)

    def one(c):
        region, language, fps, device = c.split('/')
        try:
            Walk(setup, region, language, int(fps), device, record, only=parts).run()
        except Exception as e:  # (the robot's own fault: said, and the version stays untested)
            record(dict(item=plan.item_id('run', 'Robot', 'The robot itself'), config=c, status='fail', why='the robot stopped: %r' % e))
    with ThreadPoolExecutor(jobs) as pool:
        list(pool.map(one, configs))
    return report.write(setup, stamp)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='what', required=True)
    r = sub.add_parser('run')
    r.add_argument('setup')
    r.add_argument('--only', nargs='*', default=[])
    r.add_argument('--parts', default='')
    r.add_argument('--jobs', type=int, default=1)
    r.add_argument('--all', action='store_true')
    sub.add_parser('report').add_argument('setup')
    a = sub.add_parser('accept')
    a.add_argument('setup'), a.add_argument('item'), a.add_argument('why')
    sub.add_parser('check').add_argument('report')
    sub.add_parser('stamp')
    o = p.parse_args()
    if o.what == 'stamp':
        print(report.stamp())
        return 0
    if o.what == 'check':
        ok, why = report.allows(o.report)
        print(why)
        return 0 if ok else 1
    setup = load(o.setup)
    if o.what == 'run':
        state = run(setup, o.only, [x for x in o.parts.split(',') if x], o.jobs, o.all)
    elif o.what == 'accept':
        report.accept(setup, o.item, o.why)
        state = report.write(setup, setup.get('stamp') or report.stamp())
    else:
        state = report.write(setup, setup.get('stamp') or report.stamp())
    print(state['verdict'])
    return 0 if state['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())

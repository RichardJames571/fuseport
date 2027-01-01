"""What counts as working. Only looks at what the game answered; starts nothing."""
import re

PASS, FAIL, UNTESTED = 'pass', 'fail', 'untested'
CHOICES = ('switch', 'value', 'action', 'page')


def name_of(label):
    """a row's name without what changes from run to run (numbers, versions, names of files)"""
    label = re.sub(r'"[^"]*"', '"..."', label)
    label = re.sub(r'v?\d+(\.\d+)*', '#', label)
    return label.rstrip('…').strip()


def cheat_gives(before_spoilt, cheat):
    """a one-off cheat after it was used: (result, why). before_spoilt: how many of its values were changed first"""
    writes = cheat['writes']
    if not writes:
        return UNTESTED, 'nothing it writes can be read back'
    bad = [w for w in writes if not w['readable']]
    if bad:
        return FAIL, 'the game does not have %s where the cheat looks for it' % ', '.join(w['value'] for w in bad)
    here = [w for w in writes if w['when']]
    if not here:
        return UNTESTED, 'it does nothing in this place'
    wrong = [w for w in here if w['is'] != w['want']]
    if wrong:
        return FAIL, '; '.join('%s is %d, not %d' % (w['value'], w['is'], w['want']) for w in wrong)
    if before_spoilt < len([w for w in here if w['want'] > 0]) or not before_spoilt:
        return UNTESTED, 'the values were right already, so nothing was seen to change'
    return PASS, ', '.join('%s = %d' % (w['value'], w['is']) for w in here[:5])


def values_kept(before, after, label):
    """what a cheat gave, after the game was saved and started again"""
    a = {w['value']: w for c in before['cheats'] if c['label'] == label for w in c['writes'] if w['readable']}
    b = {w['value']: w for c in after['cheats'] if c['label'] == label for w in c['writes'] if w['readable']}
    if not a:
        return UNTESTED, 'its values could not be read'
    lost = ['%s was %d, is %s' % (k, w['is'], b[k]['is'] if k in b else 'gone') for k, w in a.items() if k not in b or b[k]['is'] != w['is']]
    return (FAIL, 'not in the save: ' + '; '.join(lost)) if lost else (PASS, 'still there after saving and starting again')


def gift(label, before, after):
    """one of the larger gifts, by the game's own records"""
    def n(f, k):
        return f.get(k, -1)
    if label == 'Recruit every character':
        if n(before, 'allies') >= n(before, 'characters'):
            return UNTESTED, 'everybody was an ally already'
        ok = n(after, 'allies') == n(after, 'characters') > n(before, 'allies')
        return PASS if ok else FAIL, 'allies %d, then %d of %d' % (n(before, 'allies'), n(after, 'allies'), n(after, 'characters'))
    if label == 'Highest level for all allies':
        if n(before, 'lowest') >= 100:
            return UNTESTED, 'everybody was at level 100 already'
        return PASS if n(after, 'lowest') == 100 else FAIL, 'lowest level %d, then %d' % (n(before, 'lowest'), n(after, 'lowest'))
    if label == 'All seven Dragon Balls':
        if n(before, 'dragon_balls') >= 7:
            return UNTESTED, 'all seven were there already'
        return PASS if n(after, 'dragon_balls') == 7 else FAIL, 'Dragon Balls %d, then %d' % (n(before, 'dragon_balls'), n(after, 'dragon_balls'))
    return UNTESTED, 'it ran, but the robot cannot read back what it gave'


def stepped(values):
    """a row with several values, stepped right: values as read after each step, the first before any"""
    if len(values) < 2:
        return FAIL, 'nothing was seen'
    if len(set(values)) < 2:
        return FAIL, 'stays at "%s"' % values[0]
    return PASS, ', '.join(dict.fromkeys(values))


def flashes(events, page):
    """white (or black) pictures between two others while a page came and went"""
    f = [e for e in events if e.get('ev') == 'flash']
    if not f:
        return PASS, 'no flash'
    worst = max(f, key=lambda e: e['percent'] * e['pictures'])
    return FAIL, '%d flash%s on %s, the worst %s over %d%% of the screen for %d picture%s (frame %d)' % (
        len(f), 'es' if len(f) > 1 else '', page, 'light' if worst['light'] else 'dark', worst['percent'], worst['pictures'],
        's' if worst['pictures'] > 1 else '', worst['from'])


def picture(path):
    """a window's picture (PPM, 8 bit): width, height, its bytes"""
    with open(path, 'rb') as f:
        data = f.read()
    m = re.match(rb'P6\s+(\d+)\s+(\d+)\s+255\s', data)
    return int(m.group(1)), int(m.group(2)), memoryview(data)[m.end():]


def differs(a, b, part):
    """how much of that part of two pictures is different, 0..1 (1: not even the same size)"""
    (w, h, p), (w2, h2, q) = picture(a), picture(b)
    if (w, h) != (w2, h2):
        return 1.0
    n = other = 0
    for y in range(int(part[1] * h), int(part[3] * h), 3):
        for x in range(int(part[0] * w), int(part[2] * w), 3):
            i = (y * w + x) * 3
            n += 1
            other += abs(p[i] - q[i]) + abs(p[i + 1] - q[i + 1]) + abs(p[i + 2] - q[i + 2]) > 60
    return other / max(n, 1)


def looks(before, again, after, part):
    """a setting seen in the picture: it changes more than the game's own movement does between two pictures"""
    if not before or not again or not after:
        return UNTESTED, 'no picture came'
    still, now = differs(before, again, part), differs(again, after, part)
    why = '%.1f%% of the picture changes (%.1f%% by itself)' % (now * 100, still * 100)
    if now > max(0.004, 3 * still):
        return PASS, why
    return (UNTESTED if still > 0.05 else FAIL), why + (': too much movement to tell' if still > 0.05 else '')

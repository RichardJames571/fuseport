"""What has to be tried, and where. The items come from the running game's own lists; this file only says in which
versions each has to have passed."""
import itertools

from judge import CHOICES, name_of

REGIONS = {'USA': '00040000001aa900', 'EUR': '00040000001aaa00'}
LANGUAGES = ['English', 'French', 'German', 'Italian', 'Spanish']
FPS = [30, 60]
DEVICES = ['keyboard', 'gamepad']
# pages whose rows read or change the game's memory: in every language too, because the places move with it
MEMORY_PAGES = ('Cheats', 'Edit characters')
MEMORY_ROWS = ('QR code and bonus rewards',)


def config(region, language, fps, device):
    return '%s/%s/%d/%s' % (region, language, fps, device)


MAIN = [config(r, 'English', f, d) for r, f, d in itertools.product(REGIONS, FPS, DEVICES)]
BY_LANGUAGE = [config(r, l, 30, 'keyboard') for r in REGIONS for l in LANGUAGES[1:]]
ALL = MAIN + BY_LANGUAGE


def item_id(area, page, label=''):
    return '|'.join((area, page, name_of(label)))


def needed(item):
    """the configurations an item has to have passed in"""
    area, page, label = item.split('|')
    if area == 'game':
        return MAIN + BY_LANGUAGE
    if area == 'menu' and (page in MEMORY_PAGES or label in MEMORY_ROWS):
        return ALL
    if area == 'run':
        return ALL
    return MAIN


def items(listed):
    """the menu's list as items: one for every row that can be chosen"""
    found = {}
    for e in listed:
        if e['ev'] == 'item' and e['kind'] in CHOICES:
            found.setdefault(item_id('menu', e['page'], e['label']), e['kind'])
        elif e['ev'] == 'item' and e['kind'] == 'dead':
            found.setdefault(item_id('menu', e['page'], e['label']), 'dead')
    return found


# the game's own pages that can be opened straight from the field (robot_game.cpp): number, name, the layout that must come up
GAME_PAGES = [
    (0, 'Team Edit', 'team01a_b.bl'), (1, 'Gasha', 'gasya_b.bl'), (2, 'Changing Room', 'charamake03_b.bl'),
    (4, 'StreetPass', 'suretigai_top_b.bl'), (5, 'Quiz', 'quiz'), (7, 'Clothing Shop', 'shop_cos'), (8, 'Location', 'location_b.bl'),
    (9, 'Login bonus', 'loginbonus_b.bl'), (10, 'Tips', 'loading_tipslist_b.bl'), (3, 'Multiplayer', 'net_top'),
]

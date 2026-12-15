"""More languages for fuseport (French, German, Italian, Spanish): from the player's own EU 2.2.0 update (title
0004000E001AAA00), a language version of the USA update's RomFS for each, romfs_update_<de|fr|es|it>.bin next to
romfs_update.bin. The game (the USA one) is told the language at start-up by the profile's "language" rule, which
also names these files. Standard library only (run by builder.py; also by hand:
    python languages.py <USA romfs_update.bin> <EU update romfs.bin> <de|fr|es|it> <out>)

Each file is the USA update's archive (DOF_patch.cpk, a CRI CPK) with, for its language:
  - message/msg_<lg>.jmsg, the game's text (also in place of the short French/Spanish ones packed in pac/system.jarc,
    which would win over it);
  - the pictures with words, the fonts and the name order of each package: a member ".../<lg>/<name>" of the EU's
    pac/<pkg>_<lg>.jarc goes in place of ".../en/<name>" in the USA's pac/<pkg>.jarc (the USA code asks for the en
    ones only), and name_sort_<lg>.bin in place of name_sort_en.bin;
  - special/*_<lg>_eu.jarc (scenes the game asks for by the language's name);
  - ui/picture/<lg>/<name> (a picture with words) in place of ui/picture/<name>.
Everything else stays the USA update's (its own changes kept). Nothing of the game is in this file.
"""
import os
import struct
import sys

LANGS = ("de", "fr", "es", "it")


class Unexpected(ValueError):
    """The files are not as this module expects them (another version, or a damaged file)."""


def need(cond, what):
    if not cond:
        raise Unexpected(what)
EU_UPDATE = "0004000e001aaa00"  # the EU release's update title

# column storage (high nibble) and types (low nibble) of CRI @UTF tables
ZERO, CONST, ROW = 0x10, 0x30, 0x50
FMT = {0: '>B', 1: '>b', 2: '>H', 3: '>h', 4: '>I', 5: '>i', 6: '>Q', 7: '>q', 8: '>f'}
STR, DATA = 0xA, 0xB


def utf_read(b):
    """@UTF table -> (name, columns [(name, storage, type, const)], rows [dict])."""
    need(b[:4] == b'@UTF', 'a table of the archive is damaged')
    size, = struct.unpack('>I', b[4:8])
    t = b[8:8 + size]
    rows_off, str_off, data_off, name_off, ncol, rowlen, nrows = struct.unpack('>IIIIHHI', t[:24])

    def s(o):
        e = t.index(b'\0', str_off + o)
        return t[str_off + o:e].decode('utf-8', 'replace')

    def val(typ, p):
        if typ in FMT:
            n = struct.calcsize(FMT[typ])
            return struct.unpack(FMT[typ], t[p:p + n])[0], n
        if typ == STR:
            o, = struct.unpack('>I', t[p:p + 4])
            return s(o), 4
        if typ == DATA:
            o, l = struct.unpack('>II', t[p:p + 8])
            return t[data_off + o:data_off + o + l], 8
        raise ValueError('type %x' % typ)

    cols, p = [], 24
    for _ in range(ncol):
        fl = t[p]
        no, = struct.unpack('>I', t[p + 1:p + 5])
        p += 5
        st, typ, const = fl & 0xF0, fl & 0x0F, None
        if st == CONST:
            const, n = val(typ, p)
            p += n
        cols.append((s(no), st, typ, const))
    rows = []
    for r in range(nrows):
        p, d = rows_off + r * rowlen, {}
        for name, st, typ, const in cols:
            if st == ROW:
                d[name], n = val(typ, p)
                p += n
            elif st == CONST:
                d[name] = const
            elif st == ZERO:
                d[name] = '' if typ == STR else b'' if typ == DATA else 0
        rows.append(d)
    return s(name_off), cols, rows


def utf_write(name, cols, rows):
    """A @UTF table from (name, columns [(name, storage, type, const)], rows): every ROW column per row."""
    strings, spos = bytearray(b'<NULL>\0'), {'<NULL>': 0}

    def sref(x):
        if x not in spos:
            spos[x] = len(strings)
            strings.extend(x.encode('utf-8') + b'\0')
        return spos[x]

    data = bytearray()

    def enc(typ, v):
        if typ in FMT:
            return struct.pack(FMT[typ], v)
        if typ == STR:
            return struct.pack('>I', sref(v))
        if typ == DATA:
            o = len(data)
            data.extend(v)
            return struct.pack('>II', o, len(v))
        raise ValueError(typ)

    sref(name)
    schema = bytearray()
    for cn, st, typ, const in cols:
        schema += bytes([st | typ]) + struct.pack('>I', sref(cn))
        if st == CONST:
            schema += enc(typ, const)
    rowbytes = bytearray()
    rowlen = 0
    for r in rows:
        one = bytearray()
        for cn, st, typ, const in cols:
            if st == ROW:
                one += enc(typ, r[cn])
        rowlen = len(one)
        rowbytes += one
    rows_off = 24 + len(schema)
    str_off = rows_off + len(rowbytes)
    data_off = str_off + len(strings)
    while data_off % 8:  # (CRI pads the strings so the data starts aligned)
        strings += b'\0'
        data_off += 1
    body = struct.pack('>IIIIHHI', rows_off, str_off, data_off, sref(name), len(cols), rowlen, len(rows))
    body += schema + rowbytes + strings + data
    while len(body) % 8:
        body += b'\0'
    return b'@UTF' + struct.pack('>I', len(body)) + body


def utf_chunk(magic, utf):
    """A CPK table chunk: 4-byte magic, 0xFF, 3 zero bytes, u64 size (little end), the @UTF table."""
    return magic + b'\xff\0\0\0' + struct.pack('<Q', len(utf)) + utf


# ---- RomFS level 3 (the game's files: one archive in each)
def romfs_files(f):
    """[(name, offset in the image, size)] of a RomFS level-3 image (an open file)."""
    f.seek(0)
    hd = struct.unpack('<10I', f.read(0x28))
    need(hd[0] == 0x28, 'not a RomFS image')
    f.seek(hd[7])
    fm = f.read(hd[8])
    out, o = [], 0
    while o + 0x20 <= len(fm):
        _p, _sib, do, size, _hn, nl = struct.unpack_from('<IIQQII', fm, o)
        out.append((fm[o + 0x20:o + 0x20 + nl].decode('utf-16-le'), hd[9] + do, size))
        o += 0x20 + (nl + 3) // 4 * 4
    return out


def romfs_hash(parent, name):
    x = parent ^ 123456789
    for c in name.encode('utf-16-le')[::2]:  # (ASCII names)
        x = (((x >> 5) | (x << 27)) & 0xFFFFFFFF) ^ c
    return x


def romfs_one(name, size):
    """The head of a RomFS level-3 image whose root folder holds one file of size bytes (its data follows)."""
    nb = 3
    dirmeta = struct.pack('<6I', 0, 0xFFFFFFFF, 0xFFFFFFFF, 0, 0xFFFFFFFF, 0)
    dirhash = [0xFFFFFFFF] * nb
    dirhash[romfs_hash(0, '') % nb] = 0
    filehash = [0xFFFFFFFF] * nb
    filehash[romfs_hash(0, name) % nb] = 0
    nm = name.encode('utf-16-le')
    fm = struct.pack('<IIQQII', 0, 0xFFFFFFFF, 0, size, 0xFFFFFFFF, len(nm)) + nm + b'\0' * (-len(nm) % 4)
    dh, fh = struct.pack('<%dI' % nb, *dirhash), struct.pack('<%dI' % nb, *filehash)
    o = 0x28
    dho = o; o += len(dh)
    dmo = o; o += len(dirmeta)
    fho = o; o += len(fh)
    fmo = o; o += len(fm)
    dat = (o + 15) // 16 * 16
    head = struct.pack('<10I', 0x28, dho, len(dh), dmo, len(dirmeta), fho, len(fh), fmo, len(fm), dat)
    head += dh + dirmeta + fh + fm
    return head + b'\0' * (dat - len(head))


PATCH_CPK = 'DOF_patch.cpk'  # (the update's archive; a game file with the update in it holds DOF.cpk too)


class Cpk:
    """A CPK: a bare .cpk, or the update's archive inside a RomFS level-3 image."""

    def __init__(self, path):
        self.f = open(path, 'rb')
        head = self.at(0, 4)
        if head == b'CPK ':
            self.base = 0
        else:
            files = romfs_files(self.f)
            found = [o for n, o, _s in files if n == PATCH_CPK]
            if not found:
                raise ValueError('%s holds no %s' % (os.path.basename(path), PATCH_CPK))
            self.base = found[0]
        self.hname, self.hcols, hrows = self.table(0, b'CPK ')
        self.header = hrows[0]
        self.tname, self.tcols, self.toc = self.table(self.header['TocOffset'], b'TOC ')
        cs, to = self.header.get('ContentOffset', 0), self.header['TocOffset']
        self.data_base = min(cs, to) if cs else to  # (FileOffset counts from here)

    def at(self, o, n):
        self.f.seek(o)
        return self.f.read(n)

    def table(self, off, magic):
        h = self.at(self.base + off, 16)
        need(h[:4] == magic, 'the archive has no %s table where its header says' % magic.decode().strip())
        return utf_read(self.at(self.base + off + 16, struct.unpack('<Q', h[8:16])[0]))

    def path(self, r):
        return (r['DirName'] + '/' if r.get('DirName') else '') + r['FileName']

    def stored(self, r):
        """The entry's bytes as stored (compressed if FileSize < ExtractSize)."""
        return self.at(self.base + self.data_base + r['FileOffset'], r['FileSize'])


# ---- CRI layla (the CPK's compression), decompress only
def layla_decompress(d):
    need(d[:8] == b'CRILAYLA', 'a packed file is damaged')
    usize, hsize = struct.unpack('<II', d[8:16])
    out = bytearray(usize + 0x100)
    out[:0x100] = d[16 + hsize:16 + hsize + 0x100]
    src = d[16:16 + hsize]
    pos, bit, val = len(src) - 1, 0, 0  # bits are read from the end backwards

    def bits(n):
        nonlocal pos, bit, val
        r = 0
        for _ in range(n):
            if bit == 0:
                need(pos >= 0, 'a packed file is cut short')
                val, bit, pos = src[pos], 8, pos - 1
            bit -= 1
            r = (r << 1) | ((val >> bit) & 1)
        return r

    w = usize + 0x100 - 1
    end = 0x100
    while w >= end:
        if bits(1):
            back = bits(13) + 3
            n, lv = 3, 0
            for lb in (2, 3, 5, 8):
                lv = bits(lb)
                n += lv
                if lv != (1 << lb) - 1:
                    break
            else:
                while lv == 255:
                    lv = bits(8)
                    n += lv
            for _ in range(n):
                out[w] = out[w + back]
                w -= 1
        else:
            out[w] = bits(8)
            w -= 1
    return bytes(out[:usize + 0x100])


def plain(c, r):
    d = c.stored(r)
    if r['FileSize'] == r['ExtractSize']:
        return d
    # (the USA update's archive has the "CRILAYLA" mark of its packed files blanked: the game goes by the sizes)
    return layla_decompress(b'CRILAYLA' + d[8:])


# ---- jARC packages
def jarc_members(b):
    need(b[:4] == b'jARC', 'a package is damaged')
    _tot, _ver, cnt = struct.unpack_from('<III', b, 4)
    out = []
    for i in range(cnt):
        off, size, noff, h, z = struct.unpack_from('<5I', b, 16 + i * 20)
        out.append([b[noff:b.index(b'\0', noff)].decode('ascii'), off, size])
    return out


def jarc_replace(b, new):
    """The package with members replaced ({name: bytes}): entries, names and order kept, data laid out again."""
    ms = jarc_members(b)
    need(ms, 'an empty package')
    first = min(m[1] for m in ms)
    cnt = len(ms)
    need(ms and first >= 16 + 20 * cnt and all(struct.unpack_from('<I', b, 16 + i * 20 + 8)[0] < first
                                                  for i in range(cnt)), 'a package is laid out differently')
    head = bytearray(b[:first])  # header, entries, names (and padding) as they were
    data = bytearray()
    at = first
    for i, (name, off, size) in sorted(enumerate(ms), key=lambda x: x[1][1]):
        d = new.get(name, b[off:off + size])
        struct.pack_into('<II', head, 16 + i * 20, at, len(d))
        data += d
        pad = -len(d) % 0x80
        data += b'\0' * pad
        at += len(d) + pad
    out = head + data
    struct.pack_into('<I', out, 4, len(out))
    return bytes(out)


# ---- the archive
def write_cpk(usa, entries):
    """entries: [(dir, name, stored bytes, extract size)] -> CPK bytes in the USA archive's layout."""
    key = lambda d, n: ((d + '/' if d else '') + n).lower()
    entries = sorted(entries, key=lambda e: key(e[0], e[1]))
    # (the game finds files by a search in this order: the USA's own files must keep the order they had)
    old = [key(r['DirName'], r['FileName']) for r in usa.toc]
    new_keys = [key(e[0], e[1]) for e in entries]
    need([k for k in new_keys if k in set(old)] == old, 'the US archive is sorted differently')
    align, content = usa.header.get('Align', 32), 2048
    for k in ('ItocOffset', 'ItocSize', 'GtocOffset', 'GtocSize', 'HtocOffset', 'HtocSize'):
        need(not usa.header.get(k), 'the US archive has a %s table' % k)
    body = bytearray()
    rows = []
    # (some USA archives' tables have more per-row columns than the ones set below, such as "ID": every column is
    # filled, from the USA file's own row where it has one, else empty; a new file gets the next free ID)
    orig = {key(r['DirName'], r['FileName']): r for r in usa.toc}
    next_id = max([r['ID'] for r in usa.toc if isinstance(r.get('ID'), int)] + [-1]) + 1
    for d, n, data, ext in entries:
        off = len(body)
        src = orig.get(key(d, n))
        row = {cn: src[cn] if src is not None and cn in src else '' if typ == STR else b'' if typ == DATA else 0
               for cn, st, typ, const in usa.tcols if st == ROW}
        if 'ID' in row and src is None:
            row['ID'], next_id = next_id, next_id + 1
        row.update({'DirName': d, 'FileName': n, 'FileSize': len(data), 'ExtractSize': ext, 'FileOffset': off,
                    'Info': 0, 'UserString': ''})
        rows.append(row)
        body += data
        body += b'\0' * (-len(body) % align)
    toc_utf = utf_write(usa.tname, usa.tcols, rows)
    toc_off = content + len(body)
    toc = utf_chunk(b'TOC ', toc_utf)
    hdr = dict(usa.header)
    hdr.update(ContentOffset=content, TocOffset=toc_off, TocSize=len(toc), EtocOffset=0, EtocSize=0,
               Files=len(rows), EnabledDataSize=len(body), EnabledPackedSize=sum(e[3] for e in entries))
    head = utf_chunk(b'CPK ', utf_write(usa.hname, usa.hcols, [hdr]))
    need(len(head) <= content - 6, 'the archive header is too big')
    out = bytearray(head) + b'\0' * (content - len(head))
    out[content - 6:content] = b'(c)CRI'
    return bytes(out + body + toc)




def make(usa_path, eu_path, lg, out_path, fonts=True):
    """romfs_update_<lg>.bin from the USA update's RomFS and the EU update's. fonts: the language's own fonts too
    (letters the English ones lack: a small font's u-umlaut showed as "?"); the redrawn sharp text still applies."""
    need(lg in LANGS, 'unknown language ' + str(lg))
    usa, eu = Cpk(usa_path), Cpk(eu_path)
    E = {eu.path(r): r for r in eu.toc}
    msg_name = 'message/msg_%s.jmsg' % lg
    need(msg_name in E, 'the European update has no ' + msg_name)
    msg_plain = plain(eu, E[msg_name])
    entries, changed = [], []
    have = set()
    for r in usa.toc:
        p = usa.path(r)
        have.add(p)
        stored, ext = usa.stored(r), r['ExtractSize']
        # (a loose picture with words: the EU has ui/picture/<lg>/<name> where the USA code asks for ui/picture/<name>)
        loose = E.get(p.replace('ui/picture/', 'ui/picture/%s/' % lg, 1)) if p.startswith('ui/picture/') else None
        if loose:
            stored, ext = eu.stored(loose), loose['ExtractSize']
            changed.append('%s: the %s one' % (p, lg))
        if p.startswith('pac/') and p.endswith('.jarc'):
            loc = E.get(p[:-5] + '_' + lg + '.jarc')
            ub = plain(usa, r)
            names = {m[0] for m in jarc_members(ub)}
            new = {}
            # (the USA pac/system.jarc packs short French/Spanish text files (only the credits) that win over the
            # loose ones: they get the full text too, else the menus of those languages are blank)
            if msg_name in names:
                new[msg_name] = msg_plain
            if loc:
                lb = plain(eu, loc)
                for name, off, size in jarc_members(lb):  # (pictures with words, fonts, name order)
                    if name.endswith('.jfnt') and not fonts:
                        continue
                    for a, b in (('/%s/' % lg, '/en/'), ('name_sort_%s.bin' % lg, 'name_sort_en.bin')):
                        if a in name and name.replace(a, b) in names:
                            new[name.replace(a, b)] = lb[off:off + size]
            if new:
                stored = jarc_replace(ub, new)
                ext = len(stored)
                changed.append('%s: %s' % (p, ', '.join(sorted(new))))
        entries.append((r['DirName'], r['FileName'], stored, ext))
    for p, r in E.items():
        if p in have:
            continue
        if p == 'message/msg_%s.jmsg' % lg or (p.startswith('special/') and p.endswith('_%s_eu.jarc' % lg)):
            entries.append((r['DirName'], r['FileName'], eu.stored(r), r['ExtractSize']))
            changed.append('added ' + p)
    need('added ' + msg_name in changed or any(msg_name in c for c in changed), 'no text for ' + lg)
    cpk = write_cpk(usa, entries)
    try:
        with open(out_path + '.tmp', 'wb') as f:
            f.write(romfs_one(PATCH_CPK, len(cpk)))
            f.write(cpk)
        os.replace(out_path + '.tmp', out_path)  # (whole or not at all: the game never sees half a file)
    finally:
        if os.path.exists(out_path + '.tmp'):
            os.remove(out_path + '.tmp')
    return changed



if __name__ == "__main__":
    for line in make(*sys.argv[1:5]):
        print(line)

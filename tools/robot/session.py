"""One run of the game that the robot drives: commands go into a file the game reads (RECOMP_LIVE), answers come back
as lines of JSON (RECOMP_ROBOT). See runtime/robot.h in the patched 3dsrecomp."""
import json
import os
import subprocess
import time


class Stopped(Exception):
    """The game closed by itself, or no longer answers."""


KEYS = {  # what the robot presses, by what it is for
    'keyboard': dict(up='Up', down='Down', left='Left', right='Right', ok='Return', back='Backspace', menu='Escape'),
    'gamepad': dict(up='btn:dpup', down='btn:dpdown', left='btn:dpleft', right='btn:dpright', ok='btn:a', back='btn:b',
                    menu='btn:guide'),
}


class Session:
    def __init__(self, command, folder, env, device='keyboard', patience=40):
        self.folder, self.device, self.patience = folder, device, patience
        os.makedirs(folder, exist_ok=True)
        self.live_path = os.path.join(folder, 'live.txt')
        self.out_path = os.path.join(folder, 'robot.jsonl')
        for p in (self.live_path, self.out_path):
            open(p, 'w').close()
        self.events, self.part, self.asked = [], b'', 0
        self.out = open(self.out_path, 'rb')
        e = dict(os.environ)
        e.update(env)
        e.update(RECOMP_LIVE=self.live_path, RECOMP_ROBOT=self.out_path)
        self.console = open(os.path.join(folder, 'console.txt'), 'wb')
        flags = {}
        if os.name == 'nt':  # its window neither takes the focus nor comes to the front
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 4  # SW_SHOWNOACTIVATE
            flags = dict(startupinfo=si, creationflags=0x00004000)  # below normal priority: the PC stays usable
        self.process = subprocess.Popen(command, cwd=folder, env=e, stdin=subprocess.DEVNULL, stdout=self.console,
                                        stderr=subprocess.STDOUT, **flags)
        self.restarting = False

    # ---- talking to it
    def send(self, *lines):
        with open(self.live_path, 'a', encoding='utf-8', newline='\n') as f:
            f.write(''.join(l + '\n' for l in lines))

    def read(self):
        """the events that came since the last call"""
        self.part += self.out.read()
        *lines, self.part = self.part.split(b'\n')
        new = []
        for l in lines:
            try:
                new.append(json.loads(l))
            except ValueError:
                new.append({'ev': 'unreadable', 'text': l.decode('utf-8', 'replace')})
        self.events += new
        return new

    def wait(self, fits, seconds=None, what='an answer'):
        """the first event from now on that fits"""
        end = time.monotonic() + (seconds or self.patience)
        start = len(self.events)
        while True:
            self.read()
            for e in self.events[start:]:
                if fits(e):
                    return e
            start = len(self.events)
            if not self.running():
                self.read()
                for e in self.events[start:]:
                    if fits(e):
                        return e
                raise Stopped('the game closed by itself (code %s) while waiting for %s' % (self.process.poll(), what))
            if time.monotonic() > end:
                raise Stopped('the game gave no answer for %d s (%s)' % (seconds or self.patience, what))
            time.sleep(0.01)

    def running(self):
        """(on Windows a restart is a new process: the first one's end tells nothing while lines keep coming)"""
        if self.process.poll() is None:
            return True
        if any(e.get('ev') == 'restart' for e in self.events):
            try:
                return time.time() - os.path.getmtime(self.out_path) < self.patience
            except OSError:
                return False
        return False

    def ask(self, what, event, seconds=None):
        self.asked += 1
        tag = 't%d' % self.asked
        self.read()
        self.send('ROBOT %s %s' % (what, tag))
        return self.wait(lambda e: e.get('ev') == event and e.get('tag') == tag, seconds, what.lower())

    def see(self):
        return self.ask('SEE', 'see')

    def facts(self, seconds=None):
        return self.ask('FACTS', 'facts', seconds)

    def list(self):
        self.read()
        n = len(self.events)
        self.send('ROBOT LIST')
        self.wait(lambda e: e.get('ev') == 'list_end', what='the list of the menu')
        return [e for e in self.events[n:] if e['ev'] in ('page', 'item')]

    def press(self, *what):
        self.send(*['KEY ' + KEYS[self.device][w] for w in what])

    def pause(self, frames):
        self.send('WAIT %d' % frames)

    def close(self):
        """ends the run; true: it ended as asked"""
        if self.process.poll() is None:
            self.send('QUIT')
            try:
                self.process.wait(15)
            except subprocess.TimeoutExpired:
                self.process.kill()  # (the one process this object started)
                self.process.wait()
                return False
        elif self.running():
            self.send('QUIT')
            time.sleep(3)
        self.read()
        self.out.close()
        self.console.close()
        return self.process.returncode == 0

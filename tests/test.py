#!/usr/bin/python3
"""Tries dwm-overview with a dwm that has the patch, in a hidden display.   test.py DWM [FOLDER for pictures]

The session is not touched: the display is a Xephyr window that is never shown, with a home folder of its own.
Needs Xephyr and xdotool. The windows are plain colours, so every one can be found again on the screen."""
import ctypes
import importlib.machinery
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
PROGRAM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dwm-overview')
W, H = 1600, 1000
COLOURS = {'editor': 0x202060, 'build': 0x206020, 'log': 0x602020, 'browser': 0x606020, 'mail': 0x206060, 'music': 0x602060,
           'notes': 0x704020}
HIDDEN = """import ctypes, time
x = ctypes.CDLL('libX11.so.6'); x.XOpenDisplay.restype = ctypes.c_void_p
d = ctypes.c_void_p(x.XOpenDisplay(None)); w = x.XCreateSimpleWindow(d, x.XDefaultRootWindow(d), 0, 0, %d, %d, 0, 0, 0)
x.XSync(d, 0); print(w, flush=True); time.sleep(100000)""" % (W, H)
WINDOW = """import sys, gi
gi.require_version('Gtk', '3.0'); from gi.repository import Gtk
w = Gtk.Window(title=sys.argv[1]); w.set_app_paintable(True)
rgb = [int(sys.argv[2][i:i + 2], 16) / 255 for i in (0, 2, 4)]
w.connect('draw', lambda _w, cr: (cr.set_source_rgb(*rgb), cr.paint(), True)[2]); w.connect('destroy', Gtk.main_quit)
w.show(); Gtk.main()"""

x = ctypes.CDLL('libX11.so.6')
x.XOpenDisplay.restype, x.XDefaultRootWindow.restype, x.XInternAtom.restype = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong
home, running, good, bad = tempfile.mkdtemp(prefix='dwm-overview-test-'), [], 0, 0
number = next(n for n in range(90 + os.getpid() % 100, 300) if not os.path.exists('/tmp/.X11-unix/X%d' % n))
env = {'DISPLAY': ':%d' % number, 'HOME': home, 'XDG_RUNTIME_DIR': home, 'LANG': 'C.UTF-8', 'NO_AT_BRIDGE': '1',
       'PATH': home + '/bin:/usr/bin:/bin', 'GDK_BACKEND': 'x11', 'DBUS_SESSION_BUS_ADDRESS': 'disabled:'}


def start(*command, **more):
    running.append(subprocess.Popen(command, env=more.pop('env', env), **more))
    return running[-1]


def do(*command):
    return subprocess.run(command, env=env, capture_output=True, text=True).stdout.strip()


def until(test, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if test():
            return True
        time.sleep(0.03)
    return False


def say(fine, text):
    global good, bad
    good, bad = good + bool(fine), bad + (not fine)
    print('ok ' if fine else 'BAD', text, flush=True)


def key(name):
    do('xdotool', 'key', name)
    time.sleep(0.35)


def xid(name):
    return do('xdotool', 'search', '--name', '^%s$' % name).split()[:1]


def window(name):
    start(sys.executable, '-c', WINDOW, name, '%06x' % COLOURS[name])
    until(lambda: xid(name))
    time.sleep(0.5)             # it has to be seen for a quarter of a second


def screen():
    """The pixels of the screen as numbers, row by row."""
    d = ctypes.c_void_p(x.XOpenDisplay(env['DISPLAY'].encode()))
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-f', 'x11grab', '-draw_mouse', '0', '-video_size', '%dx%d' % (W, H), '-i',
                          env['DISPLAY'], '-frames:v', '1', '-pix_fmt', 'bgr0', '-f', 'rawvideo', '-'], capture_output=True).stdout
    x.XCloseDisplay(d)
    return memoryview(raw).cast('I')


def spot(name, picture=None):
    """The middle of what has the colour of this window; None if it is not on the screen."""
    picture, colour, rows, columns = picture or screen(), COLOURS[name], [], []
    for y in range(0, H, 4):
        found = [i for i in range(0, W, 4) if all(abs((picture[y * W + i] >> s & 255) - (colour >> s & 255)) < 4 for s in (0, 8, 16))]
        if len(found) > 5:
            rows.append(y)
            columns += found
    return ((min(columns) + max(columns)) // 2, (min(rows) + max(rows)) // 2) if len(rows) > 5 else None


def card(place):
    """The number of the workspace whose card is at this place."""
    count, _, wx, wy, ww, wh = about[:6]
    columns, scale = overview.grid(count, ww, wh, ww, wh)
    w, h, rows = round(ww * scale), round(wh * scale), -(-count // columns)
    left = wx + (ww - columns * w - (columns - 1) * overview.GAP) // 2
    top = wy + (wh - rows * (h + overview.HEAD) - (rows - 1) * overview.GAP) // 2
    if isinstance(place, int):          # the other way round: the middle of a card
        return (left + (place - 1) % columns * (w + overview.GAP) + w // 2,
                top + (place - 1) // columns * (h + overview.HEAD + overview.GAP) + h // 2)
    return place and 1 + (place[0] - left) // (w + overview.GAP) + columns * ((place[1] - top) // (h + overview.HEAD + overview.GAP))


def cards(*names):
    picture = screen()
    return [card(spot(name, picture)) for name in names]


def opened():
    return bool(do('xdotool', 'search', '--onlyvisible', '--class', '^dwm-overview$'))


def show():
    global about
    p = start(PROGRAM, stderr=errors)
    if not until(opened):
        say(False, 'it opens')
    time.sleep(0.3)
    about = dwm.windows()[0]
    return p


def gone(p):
    return until(lambda: p.poll() is not None, 3) and not opened()


def focused():
    return do('xdotool', 'getwindowname', do('xdotool', 'getwindowfocus'))


def seen():
    """The windows of the workspace that is shown."""
    return sorted(name for name in COLOURS if xid(name) and 0 <= int(do('xdotool', 'getwindowgeometry', '--shell', *xid(name)).split('X=')[1].split()[0]) < W)


def pull(start_at, end_at):
    do('xdotool', 'mousemove', *map(str, start_at), 'mousedown', '1')
    for i in range(1, 9):
        do('xdotool', 'mousemove', *(str(round(a + (b - a) * i / 8)) for a, b in zip(start_at, end_at)))
    do('xdotool', 'mouseup', '1')
    time.sleep(0.3)


def click(place, button='1'):
    do('xdotool', 'mousemove', *map(str, place), 'click', button)
    time.sleep(0.3)


def can_lock():
    """Would a screen locker get the keyboard and the pointer now?"""
    d = ctypes.c_void_p(x.XOpenDisplay(env['DISPLAY'].encode()))
    root, none = ctypes.c_ulong(x.XDefaultRootWindow(d)), ctypes.c_ulong(0)
    got = x.XGrabKeyboard(d, root, 0, 1, 1, none), x.XGrabPointer(d, root, 0, 4, 1, 1, none, none, none)
    x.XCloseDisplay(d)
    return got == (0, 0)


def full(name, on):
    """What a program does to fill the screen or to stop that."""
    d = ctypes.c_void_p(x.XOpenDisplay(env['DISPLAY'].encode()))
    ev = (ctypes.c_long * 24)()
    m = ctypes.cast(ev, ctypes.POINTER(overview.Message)).contents
    m.type, m.window, m.kind, m.format = 33, int(xid(name)[0]), x.XInternAtom(d, b'_NET_WM_STATE', 0), 32
    m.data[:] = [on, x.XInternAtom(d, b'_NET_WM_STATE_FULLSCREEN', 0), 0, 0, 0]
    x.XSendEvent(d, ctypes.c_ulong(x.XDefaultRootWindow(d)), 0, ctypes.c_long(1 << 20 | 1 << 19), ctypes.byref(ev))
    x.XCloseDisplay(d)
    time.sleep(0.5)


try:
    errors = open(home + '/errors', 'w+')
    os.mkdir(home + '/bin')
    os.symlink(PROGRAM, home + '/bin/dwm-overview')         # for the key
    parent = start(sys.executable, '-c', HIDDEN, env=os.environ, stdout=subprocess.PIPE, text=True)
    start('Xephyr', env['DISPLAY'], '-parent', parent.stdout.readline().strip(), '-screen', '%dx%d' % (W, H), '-ac', '-noreset',
          '-nolisten', 'tcp', '-br', env=os.environ, stderr=subprocess.DEVNULL)
    until(lambda: do('xdotool', 'getdisplaygeometry'))
    p = subprocess.run([PROGRAM], env=env, capture_output=True, text=True, timeout=10)
    say(p.returncode == 1 and 'patch' in p.stderr, 'without the patch it says so: %s' % p.stderr.strip())
    wm = start(os.path.abspath(sys.argv[1]), stderr=subprocess.DEVNULL)
    time.sleep(0.6)
    os.environ.update({name: env[name] for name in ('DISPLAY', 'HOME', 'XDG_RUNTIME_DIR')})
    overview = importlib.machinery.SourceFileLoader('overview', PROGRAM).load_module()
    dwm = overview.Dwm()

    for name in ('editor', 'build', 'log'):
        window(name)
    key('alt+2')
    window('browser')
    key('alt+m')
    window('mail')
    window('music')
    key('alt+3')
    window('notes')
    key('alt+1')
    p = show()
    found = cards(*COLOURS)
    say(found == [1, 1, 1, 2, 2, 2, 3], 'every window is in its workspace, also those behind another: %s' % found)
    say(can_lock(), 'the screen could be locked meanwhile')
    click(spot('mail'))
    say(gone(p) and focused() == 'mail' and seen() == ['browser', 'mail', 'music'] and spot('mail') and not spot('music'),
        'a click goes to that window, and it is on top')
    key('alt+t')
    p = show()
    key('Escape')
    say(gone(p) and focused() == 'mail', 'Esc: nothing has changed')
    p = show()
    key('3')
    say(gone(p) and seen() == ['notes'], 'the key 3 goes to that workspace')
    p = show()
    click(card(5))
    say(gone(p) and seen() == [], 'a click on an empty one')
    key('alt+1')
    p = show()
    pull(spot('editor'), card(5))
    say(opened() and cards('editor', 'build') == [5, 1] and 'editor' not in seen(), 'a window is pulled to workspace 5 and seen there')
    click(spot('build'))
    say(gone(p) and focused() == 'build', 'the chosen window has the focus, not the one under the pointer')
    p = show()
    key('shift+4')
    say(cards('build') == [4], 'Shift+4 sends the marked one there')
    key('alt+3')
    say(seen() == ['notes'] and opened(), 'the keys of dwm work in it')
    click(spot('music'), '2')
    say(until(lambda: not xid('music')) and until(lambda: not spot('music')) and opened(), 'the middle button closes a window')
    window('music')
    say(opened() and cards('mail') == [2], 'one that opens meanwhile is below it')
    subprocess.run([PROGRAM], env=env, timeout=10)
    say(gone(p), 'started again it closes')
    p = show()
    p.kill()
    p.wait()
    time.sleep(0.3)
    say(not opened() and focused() in COLOURS and can_lock(), 'killed: the focus is back at %s' % focused())
    for name in ('alt+1', 'alt+2', 'alt+3', 'alt+1', 'alt+2') * 3:      # nobody can see anything at this pace
        do('xdotool', 'key', name)
    key('alt+1')
    p = show()
    say(cards('mail', 'log') == [2, 1], 'the pictures are still good after flying through the workspaces')
    key('Escape')
    gone(p)
    full('log', 1)
    p = show()
    say(not spot('log') is None and dwm.windows()[0][10] and all(v != COLOURS['log'] for v in screen()[-W:]), 'over a full-screen window it covers the bar too')
    key('Escape')
    say(gone(p) and focused() == 'log', 'and gives it back')
    full('log', 0)

    key('super+Tab')
    say(until(opened), 'Super+Tab opens it')
    key('super+Tab')
    say(until(lambda: not opened()), 'and closes it')
    p = start(PROGRAM, '--wait', stderr=errors)
    until(lambda: os.path.exists(overview.PLACE))
    time.sleep(1)
    for _ in range(2):
        began = time.monotonic()
        key('super+Tab')
        fine = until(opened)
        if len(sys.argv) > 2:
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'x11grab', '-draw_mouse', '0', '-video_size', '%dx%d' % (W, H), '-i',
                            env['DISPLAY'], '-frames:v', '1', sys.argv[2] + '/overview.png'])
        key('super+Tab')
        say(fine and until(lambda: not opened()) and p.poll() is None, 'one that waits opens and closes it, and stays')
    again = subprocess.run([PROGRAM, '--wait'], env=env, capture_output=True, text=True, timeout=10)
    say(again.returncode and 'already' in again.stderr, 'a second one ends')
    p.terminate()
    say(p.wait(3) == 0 and not os.path.exists(overview.PLACE), 'told to end it leaves nothing behind')

    os.mkdir(home + '/.config')
    with open(home + '/.config/dwm-overview.conf', 'w') as f:
        f.write('# mine\nbackground = #123456\ncorners=0\nfont = Sans\naccent = blue\nnonsense\n')
    p = show()
    say(screen()[H // 2 * W + 2] & 0xffffff == 0x123456, 'colours from the file')
    key('Escape')
    gone(p)
    errors.seek(0)
    said = errors.read().splitlines()
    say(len(said) == 2 and 'line 5' in said[0] and 'line 6' in said[1], 'it names the lines it does not understand, and nothing else: %s' % said)
    say(wm.poll() is None, 'dwm still runs')
finally:
    for p in reversed(running):
        p.send_signal(signal.SIGTERM)
    shutil.rmtree(home, ignore_errors=True)
print('%d good, %d bad' % (good, bad))
sys.exit(bad > 0)

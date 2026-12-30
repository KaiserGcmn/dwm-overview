# dwm-overview

All workspaces of [dwm](https://dwm.suckless.org) at a glance, each with small pictures of its windows. Super+Tab opens it.

![Nine workspaces with their windows](screenshot.png)

Without a compositor: dwm itself makes a small picture of a window right before it hides it. Nothing runs in between,
and programs draw straight to the screen as before.

| | |
|---|---|
| click on a window | go to it |
| click beside the windows | go to the workspace |
| pull a window to another workspace | move it there |
| the cross, or the middle button | close the window |
| arrows, Tab, Return | choose a window and go to it |
| 1 to 9, with Shift | go to that workspace, send the chosen window there |
| Delete | close the chosen window |
| Esc, or Super+Tab again | back, nothing has changed |

Windows that lie beside each other are shown where they are. Those that cover each other, as in monocle, are shown side
by side, so you see what is behind.

## Install

It needs a small patch for dwm: there are ones for dwm 6.8 and for the dwm of
[devuan-config](https://github.com/KaiserGcmn/devuan-config).

    make patch DWM=~/src/dwm        # then build and install dwm as usual, and log in again
    sudo make install

`make unpatch DWM=...` and `sudo make uninstall` take both away again.

Needed: Python 3 with GTK 3 and cairo, and libXrender with its header files for dwm. On Debian and Devuan:

    sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 libxrender-dev

The key is a line in dwm's `config.h` like any other (`overviewcmd`).

## Quicker

Python and GTK need about a quarter of a second to start. A process that waits opens it at once instead; start it with your session:

    dwm-overview --wait &

It sleeps until you press the key and has about 40 MB of its own.

## Colours

Copy `dwm-overview.conf.example` to `~/.config/dwm-overview.conf`. With devuan-config the colours are those of its page
"Appearance".

## Good to know

- A picture shows the window as it was when you left its workspace. It is not live.
- A window that was never seen, such as one that opened behind another, is shown with its icon.
- A picture takes about 1 MB on a 1920x1200 screen (a third of its width and height), and is gone with the window.
- The overview holds neither the keyboard nor the pointer, so a screen locker can start while it is open.
- With several monitors it shows the workspaces of the one you are on.

## Test

    make test DWM=~/src/dwm

tries everything in a hidden display (needs Xephyr and xdotool). Your session is not touched.

## Licence

MIT, like dwm.

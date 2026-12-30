# make patch DWM=FOLDER     put the patch into the source of dwm; then build and install dwm as usual
# sudo make install         the program
# make test DWM=FOLDER      try both in a hidden display; dwm must be built there
PREFIX = /usr/local
DWM    = ../dwm

patch:
	@test -f "$(DWM)/dwm.c" || { echo "no dwm.c in $(DWM); use make patch DWM=FOLDER"; exit 1; }
	@! grep -q overview.h "$(DWM)/dwm.c" || { echo "$(DWM) has the patch already"; exit 1; }
	patch -p1 -d "$(DWM)" < patches/$$(test -f "$(DWM)/recover.h" && echo devuan-config || echo dwm-6.8).diff
	cp overview.h "$(DWM)/"
	@test ! -f "$(DWM)/config.def.h" || test ! -f "$(DWM)/config.h" || \
		echo "Your own config.h was not changed: take over the two lines with overviewcmd from config.def.h."

unpatch:
	patch -R -p1 -d "$(DWM)" < patches/$$(test -f "$(DWM)/recover.h" && echo devuan-config || echo dwm-6.8).diff
	rm -f "$(DWM)/overview.h"

install:
	install -D -m 755 dwm-overview $(DESTDIR)$(PREFIX)/bin/dwm-overview

uninstall:
	rm -f $(DESTDIR)$(PREFIX)/bin/dwm-overview

test:
	python3 tests/test.py "$(DWM)/dwm"

.PHONY: patch unpatch install uninstall test

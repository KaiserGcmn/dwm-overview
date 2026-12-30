/* What dwm-overview needs: small pictures of the windows, the list of them, and the things
 * it can ask for. dwm.c includes this file.
 *
 * The windows of a workspace that is not shown are beside the screen, and the X server
 * keeps no picture of what is there. So dwm makes one right before it hides a window or
 * lets another one cover it (keepshots). It has a third of the screen's width at most and
 * stays in the X server. Nothing runs between these moments, and no window is redirected:
 * programs draw straight to the screen as before.
 *
 * The overview sends _DWM_OVERVIEW messages to the root window and reads the list from
 * properties there: _DWM_OVERVIEW holds numbers, _DWM_OVERVIEW_NAMES the title and the
 * class of every window. While it is open they are written anew after every change; both
 * begin with the same count, so it can tell when it has read one from before and one after.
 */
#include <time.h>
#include <X11/extensions/Xrender.h>

enum { OverviewOpen, OverviewView, OverviewFocus, OverviewTag, OverviewClose }; /* also in dwm-overview */
#define SHOTAGE 250     /* ms: a window that was shown for less may not have drawn itself yet */

static long overviewserial;
static int shotfailed;

static long
msnow(void)
{
	struct timespec now;

	clock_gettime(CLOCK_MONOTONIC, &now);
	return now.tv_sec * 1000 + now.tv_nsec / 1000000;
}

static int
shoterror(Display *d, XErrorEvent *e)
{
	shotfailed = 1; /* the window has just gone */
	return 0;
}

static void
freeshot(Client *c)
{
	if (c->shot)
		XFreePixmap(dpy, c->shot);
	c->shot = None;
}

/* How much of the window is behind others, from 0 to 1? The X server tells whether it is
 * seen in whole, in part or not at all; a part is judged by the windows that are above it. */
static double
coveredshare(Client *c)
{
	Client *d;
	double area = 0;
	int w, h, below = 0;

	if (c->visibility != VisibilityPartiallyObscured)
		return c->visibility == VisibilityFullyObscured ? 1 : 0;
	for (d = c->mon->stack; d; d = d->snext) {
		if (d == c) {
			below = c->isfloating;
			continue;
		}
		if (!d->shown || below || !(d->isfloating || !c->mon->lt[c->mon->sellt]->arrange))
			continue;
		w = MIN(c->x + c->w, d->x + d->w) - MAX(c->x, d->x);
		h = MIN(c->y + c->h, d->y + d->h) - MAX(c->y, d->y);
		if (w > 0 && h > 0)
			area += (double)w * h;
	}
	return area / ((double)c->w * c->h);
}

/* Is it worth a new picture? Not when most of it is hidden, and not when a part is and there
 * is a clean one: a window that floats over it would be in the picture. */
static int
isseen(Client *c)
{
	double share = coveredshare(c);

	return share <= 0.5 && (share < 0.01 || !c->shot || c->shotof[0] != c->w || c->shotof[1] != c->h);
}

/* The picture is halved until it has its size: so every pixel of the window counts, and
 * letters stay readable. The X server does all of it. */
static void
takeshot(Client *c)
{
	int w = c->w, h = c->h, nw, nh, tw, th;
	double f = MIN((double)(c->mon->mw / 3) / w, (double)(c->mon->mh / 3) / h);
	int (*handlerbefore)(Display *, XErrorEvent *);
	XRenderPictureAttributes pa = { .subwindow_mode = IncludeInferiors, .repeat = RepeatPad };
	XRenderPictFormat *from, *to = XRenderFindVisualFormat(dpy, DefaultVisual(dpy, screen));
	Picture src, dst;
	Pixmap next, last = None;

	if (!c->visual || !(from = XRenderFindVisualFormat(dpy, c->visual)) || !to || w < 1 || h < 1)
		return;
	tw = f < 1 ? MAX(1, (int)(w * f)) : w;
	th = f < 1 ? MAX(1, (int)(h * f)) : h;
	XSync(dpy, False);
	handlerbefore = XSetErrorHandler(shoterror);
	shotfailed = 0;
	src = XRenderCreatePicture(dpy, c->win, from, CPSubwindowMode|CPRepeat, &pa);
	do {
		nw = MAX(tw, (w + 1) / 2);
		nh = MAX(th, (h + 1) / 2);
		next = XCreatePixmap(dpy, root, nw, nh, DefaultDepth(dpy, screen));
		dst = XRenderCreatePicture(dpy, next, to, CPRepeat, &pa);
		XRenderSetPictureTransform(dpy, src, &(XTransform){{
			{ XDoubleToFixed((double)w / nw), 0, 0 },
			{ 0, XDoubleToFixed((double)h / nh), 0 },
			{ 0, 0, XDoubleToFixed(1) }}});
		XRenderSetPictureFilter(dpy, src, FilterBilinear, NULL, 0);
		XRenderComposite(dpy, PictOpSrc, src, None, dst, 0, 0, 0, 0, 0, 0, nw, nh);
		XRenderFreePicture(dpy, src);
		if (last)
			XFreePixmap(dpy, last);
		last = next;
		src = dst;
		w = nw;
		h = nh;
	} while (w != tw || h != th);
	XRenderFreePicture(dpy, src);
	XSync(dpy, False);
	if (shotfailed) {
		XFreePixmap(dpy, last);
		XSync(dpy, False);
	} else {
		freeshot(c);
		c->shot = last;
		c->shotw = tw;
		c->shoth = th;
		c->shotat = msnow();
		c->shotof[0] = c->w;
		c->shotof[1] = c->h;
	}
	XSetErrorHandler(handlerbefore);
}

/* Called before the windows of m change: keeps the pictures of those that will be hidden
 * and of those that will be behind the window over, if there is one. */
void
keepshots(Monitor *m, Client *over)
{
	Client *c;
	long now = msnow();

	if (!running || overviewwin) /* it covers them all */
		return;
	for (c = m->clients; c; c = c->next)
		if (c->shown && (!ISVISIBLE(c) || (over && c != over)) && now - c->since >= SHOTAGE
		    && now - c->shotat >= SHOTAGE && isseen(c))
			takeshot(c);
}

/* The layout of a workspace as three numbers: which one, the windows in the master area and
 * its share. PERTAG is defined for a dwm in which every workspace has its own (pertag.h). */
static int
putlayout(long *v, Monitor *m, int tag)
{
	const Layout *lt = m->lt[m->sellt];
	int masters = m->nmaster;
	float share = m->mfact;
#ifdef PERTAG
	const struct TagView *t = &m->views->of[tag + 1];

	if (tag + 1 != m->views->now) {
		lt = t->lt[t->sellt];
		masters = t->nmaster;
		share = t->mfact;
	}
#endif
	v[0] = lt->arrange == tile ? 0 : lt->arrange ? 2 : 1;
	v[1] = masters;
	v[2] = share * 10000 + 0.5;
	return 3;
}

/* The list for the overview: 14 numbers about the monitor, 12 for each window, 3 for each workspace. */
static void
publishoverview(void)
{
	Client *c;
	Monitor *m = selmon;
	XClassHint ch;
	char *names, *p;
	long *v;
	static unsigned int count;
	int i = 0, n = 0, full = 0;
	size_t room;

	for (c = m->clients; c; c = c->next) {
		n++;
		full |= c->isfullscreen && ISVISIBLE(c);
	}
	v = ecalloc(14 + 12 * n + 3 * LENGTH(tags), sizeof(long));
	room = n * (sizeof(c->name) + 128) + 16;
	p = names = ecalloc(room, 1);
	p += sprintf(p, "%u", ++count) + 1;
	v[i++] = overviewserial;
	v[i++] = count;
	v[i++] = LENGTH(tags);
	v[i++] = m->tagset[m->seltags];
	v[i++] = m->wx;
	v[i++] = m->wy;
	v[i++] = m->ww;
	v[i++] = m->wh;
	v[i++] = m->mx;
	v[i++] = m->my;
	v[i++] = m->mw;
	v[i++] = m->mh;
	v[i++] = full;
	v[i++] = n;
	for (c = m->clients; c; c = c->next) {
		v[i++] = c->win;
		v[i++] = c->tags;
		v[i++] = c->x;
		v[i++] = c->y;
		v[i++] = c->w;
		v[i++] = c->h;
		v[i++] = c == m->sel;
		v[i++] = c->isfloating;
		v[i++] = c->shot;
		v[i++] = c->shotw;
		v[i++] = c->shoth;
		v[i++] = c->shotat;
		ch.res_class = ch.res_name = NULL;
		XGetClassHint(dpy, c->win, &ch);
		p += sprintf(p, "%.255s", c->name) + 1;
		p += sprintf(p, "%.120s", ch.res_class ? ch.res_class : "") + 1;
		if (ch.res_class)
			XFree(ch.res_class);
		if (ch.res_name)
			XFree(ch.res_name);
	}
	for (n = 0; n < LENGTH(tags); n++)
		i += putlayout(v + i, m, n);
	XChangeProperty(dpy, root, overviewnames, XInternAtom(dpy, "UTF8_STRING", False), 8, PropModeReplace,
		(unsigned char *)names, p - names);
	XChangeProperty(dpy, root, overviewatom, XA_CARDINAL, 32, PropModeReplace,
		(unsigned char *)v, i);
	free(names);
	free(v);
}

/* The overview is gone. The pointer is over some window now, but the one that was chosen
 * keeps the focus. */
static void
endoverview(void)
{
	XEvent ev;

	overviewwin = None;
	XDeleteProperty(dpy, root, overviewatom);
	XDeleteProperty(dpy, root, overviewnames);
	XSync(dpy, False);
	while (XCheckMaskEvent(dpy, EnterWindowMask, &ev));
	focus(selmon->sel);
}

/* Data: what to do, tags (or the window of the overview), a window, the number of the request. */
void
overviewmessage(XClientMessageEvent *ev)
{
	Client *c = wintoclient(ev->data.l[2]), *d;
	unsigned int ui = ev->data.l[1] & TAGMASK;
	long now = msnow();

	switch (ev->data.l[0]) {
	case OverviewOpen:
		if (!overviewwin)
			for (d = selmon->clients; d; d = d->next)
				if (d->shown && (now - d->since >= SHOTAGE || !d->shot) && isseen(d))
					takeshot(d);
		overviewwin = ev->data.l[1];
		XSelectInput(dpy, overviewwin, StructureNotifyMask); /* its end must be noticed */
		overviewserial = ev->data.l[3];
		break;
	case OverviewView:
		if (ui)
			view(&(Arg){ .ui = ui });
		break;
	case OverviewFocus:
		if (!c)
			break;
		if (c->mon != selmon) {
			unfocus(selmon->sel, 0);
			selmon = c->mon;
		}
		if (!ISVISIBLE(c))
			view(&(Arg){ .ui = ui & c->tags ? ui & c->tags : c->tags });
		for (d = selmon->clients; d; d = d->next)
			if (d != c && d->isfullscreen && ISVISIBLE(d))
				setfullscreen(d, 0);
		focus(c);
		restack(selmon);
		break;
	case OverviewTag:
		if (!c || !ui || c->tags == ui)
			break;
		c->tags = ui;
		focus(NULL);
		arrange(c->mon);
		break;
	case OverviewClose:
		if (c)
			closewindow(c);
		break;
	}
	if (overviewwin)
		publishoverview();
}

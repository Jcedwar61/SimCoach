"""What is clicked in the app window for the tour, and when. `at` is metres driven (or minus seconds since the start)."""
import story

L = story.L


def where(w, fx=0.5, fy=0.5):
    return w.winfo_rootx() + w.winfo_width() * fx, w.winfo_rooty() + w.winfo_height() * fy


def mark(tk, x, y, click=True):
    import time
    tk.marks.append({"t": time.monotonic(), "x": round(x), "y": round(y), "click": click})


def click(find, do=None, fx=0.5, fy=0.5):
    def go(take):
        w = find(take)
        mark(take, *where(w, fx, fy))
        (do or (lambda t, w: w.invoke()))(take, w)
    return go


def tab(name):
    def go(take):
        nb, i = take.app.nb, None
        t = getattr(take.app, name)
        for x in range(nb.winfo_width()):
            try:
                if str(nb.tabs()[nb.index(f"@{x},12")]) == str(t):
                    i = x if i is None else i
                    last = x
            except Exception:
                pass
        mark(take, nb.winfo_rootx() + (i + last) / 2, nb.winfo_rooty() + 16)
        nb.select(t)
    return go


def tick(row):
    """A box on the setup sheet."""
    def go(take):
        s = take.app.sheet_win
        it = s.checks[row]
        mark(take, *where(it[4]))
        s.toggle_item(it[0])
    return go


def typed(text, after=0.055):
    def go(take):
        e = take.app.rc_entry
        mark(take, *where(e, 0.25))
        for i, c in enumerate(text):
            take.app.root.after(int(1000 * after * (i + 6)), lambda c=c: e.insert("end", c))
        take.app.root.after(int(1000 * after * (len(text) + 12)), take.app._rc_send)
    return go


def scroll(to, secs=2.0):
    def go(take):
        cv = next(c for f in take.app.tab_set.winfo_children() for c in f.winfo_children() if c.winfo_class() == 'Canvas')
        a = cv.yview()[0]
        for i in range(61):
            q = i / 60
            take.app.root.after(int(1000 * secs * q), lambda q=q: cv.yview_moveto(a + (to - a) * q * q * (3 - 2 * q)))
    return go


def sheet_closed(take):
    w = take.app.sheet_win
    mark(take, *where(w.close_btn))
    w.close()


def finish(take):
    """Stop coaching: the report is written, and the Reports tab lists it."""
    click(lambda t: t.app.start_btn)(take)
    take.app.root.after(2600, lambda: tab("tab_rep")(take))
    take.app.root.after(6500, take.stop)


TOUR = [(-3.0, click(lambda t: t.app.start_btn)),
        (-11.0, tick(0)), (-13.5, tick(5)), (-16.0, tick(6)), (-20.0, sheet_closed),
        (2 * L + 2300, click(lambda t: t.app.view_btn)), (2 * L + 2420, tab("tab_radio")),
        (2 * L + 2520, typed("what was my last lap")), (2 * L + 3000, typed("what does trail braking mean")),
        (2 * L + 3700, typed("what's the target time")),
        (2 * L + 4750, tab("tab_laps")), (2 * L + 5450, tab("tab_set")), (2 * L + 5800, scroll(0.36)),
        (3 * L + 420, tab("tab_live")), (3 * L + 900, finish)]

"""Minimal stand-in for tkinter: enough to run the overlay's code paths."""
class TclError(Exception): pass
CLIPBOARD = {"text": ""}
POINTER = {"widget": None}      # what winfo_containing returns (tests set it)
ALL = []
class _Var:
    def __init__(self, value=None, **kw): self._v = value
    def get(self): return self._v
    def set(self, v): self._v = v
class StringVar(_Var):
    def __init__(self, value="", **kw): super().__init__(value)
class BooleanVar(_Var):
    def __init__(self, value=False, **kw): super().__init__(value)
class Widget:
    def __init__(self, parent=None, **kw):
        self.parent = parent; self.kw = dict(kw); self.children = []; self.alive = True
        self.binds = {}; self.packed = False; self.master = parent
        if parent is not None: parent.children.append(self)
        ALL.append(self)
    def pack(self, **kw):
        b = kw.get("before")
        if b is not None and not b.packed:
            raise TclError("window %r isn't packed" % b)
        self.packed = True
    def pack_forget(self): self.packed = False
    def grid(self, **kw): pass
    def place(self, **kw): self.placed = True
    def config(self, **kw):
        for k in kw:
            if k not in ("text","bg","fg","font","state","height","width","cursor","wraplength","anchor","justify","padx","pady","highlightbackground"):
                raise TclError("unknown option -" + k)
        self.kw.update(kw)
    configure = config
    def cget(self, k): return self.kw.get(k)
    def bind(self, seq, fn=None, add=None): self.binds[seq] = fn
    def bind_all(self, seq, fn=None, add=None): self._root().binds_all[seq] = fn
    def winfo_containing(self, x, y): return POINTER.get("widget")
    def winfo_children(self): return [c for c in self.children if c.alive]
    def destroy(self):
        for c in list(self.children):
            c.destroy()
        self.alive = False
        if self.parent is not None and self in self.parent.children: self.parent.children.remove(self)
    def after(self, ms, fn=None): self._root().timers.append(fn)
    def _root(self):
        w = self
        while w.parent is not None: w = w.parent
        return w
    def clipboard_get(self):
        if not CLIPBOARD["text"]: raise TclError("empty")
        return CLIPBOARD["text"]
    def clipboard_clear(self): CLIPBOARD["text"] = ""
    def clipboard_append(self, t): CLIPBOARD["text"] += t
    def update(self): pass
    def winfo_x(self): return 20
    def winfo_y(self): return 120
    def winfo_width(self): return 424
    def winfo_height(self): return 800
    def winfo_reqwidth(self): return 424
    def winfo_reqheight(self): return 800
    def winfo_screenwidth(self): return 1920
    def winfo_screenheight(self): return 1080
    def winfo_fpixels(self, v): return 96.0
    def update_idletasks(self): pass
    def click(self): return self.binds["<Button-1>"](None)
    def focus_set(self): pass
    def focus_force(self): pass
    def winfo_exists(self): return self.alive
    def protocol(self, name, fn=None): self.kw["protocol_" + name] = fn
class Tk(Widget):
    def __init__(self): super().__init__(None); self.timers = []; self.binds_all = {}
    def title(self, t=None): self.kw["title"] = t
    def attributes(self, *a): pass
    def geometry(self, g=None): self.kw["geometry"] = g
    def minsize(self, *a): pass
    def overrideredirect(self, flag): self.kw["override"] = flag
    def resizable(self, *a): pass
    def wm_frame(self): return "0x1234"
    def mainloop(self): pass
    def withdraw(self): self.kw["state"] = "withdrawn"
    def deiconify(self): self.kw["state"] = "normal"
    def lift(self): pass
    def iconbitmap(self, *a, **kw): self.kw["icon"] = kw.get("default", a[0] if a else None)
    def iconify(self): self.kw["state"] = "iconic"
    def state(self, s=None): return self.kw.get("state", "normal")
class Toplevel(Tk):
    def __init__(self, parent=None, **kw):
        Widget.__init__(self, parent, **kw); self.timers = []; self.binds_all = {}
    def transient(self, p): pass
class Frame(Widget): pass
class Label(Widget): pass
class Button(Widget):
    def invoke(self): return self.kw["command"]()
class Entry(Widget): pass
class Canvas(Widget):
    """Records items like a real canvas: ids, tags, options, coords, and a scrolled view."""
    view_h = 300                     # visible height, for scrolling (tests may change it)
    def __init__(self, parent=None, **kw):
        super().__init__(parent, **kw); self.items = []; self.tagbinds = {}; self.windows = {}
        self._next = 0; self._top = 0.0
    def config(self, **kw): self.kw.update(kw)
    configure = config
    def winfo_height(self): return self.view_h
    def _add(self, kind, a, k):
        self._next += 1
        k = dict(k); k["_id"] = self._next
        if len(a) == 1 and isinstance(a[0], (list, tuple)): a = a[0]
        self.items.append((kind, list(a), k)); return self._next
    def _match(self, it, what):
        if isinstance(what, int): return it[2]["_id"] == what
        return what == "all" or what in it[2].get("tags", ())
    def delete(self, *a):
        if not a: return
        self.items = [it for it in self.items if not any(self._match(it, w) for w in a)]
    def find_withtag(self, what): return [it[2]["_id"] for it in self.items if self._match(it, what)]
    def itemconfigure(self, what, **k):
        for it in self.items:
            if self._match(it, what): it[2].update(k)
    itemconfig = itemconfigure
    def itemcget(self, what, opt):
        for it in self.items:
            if self._match(it, what): return it[2].get(opt)
    def coords(self, what, *a):
        if len(a) == 1 and isinstance(a[0], (list, tuple)): a = a[0]
        for it in self.items:
            if self._match(it, what):
                if not a: return it[1]
                it[1][:] = list(a)
    def create_line(self, *a, **k): return self._add("line", a, k)
    def create_polygon(self, *a, **k): return self._add("poly", a, k)
    def create_text(self, *a, **k): return self._add("text", a, k)
    def create_rectangle(self, *a, **k): return self._add("rect", a, k)
    def create_oval(self, *a, **k): return self._add("oval", a, k)
    def create_window(self, x, y, window=None, **k): self.windows[id(window)] = window; return -1
    def tag_lower(self, *a): pass
    def tag_raise(self, *a): pass
    def tag_bind(self, tag, seq, fn): self.tagbinds[(tag, seq)] = fn
    def fire(self, tag, seq="<Button-1>"):
        """Act as if the mouse did seq on an item with this tag."""
        return self.tagbinds[(tag, seq)](None)
    def texts(self): return [k["text"] for t, a, k in self.items if t == "text"]
    # scrolling: the view's top, kept inside the scroll region like Tk's -confine
    def _region_h(self):
        r = self.kw.get("scrollregion")
        return float(r[3]) if r else 0.0
    def _clamp(self):
        self._top = max(0.0, min(self._top, max(0.0, self._region_h() - self.view_h)))
    def canvasy(self, y): return self._top + y
    def yview(self):
        h = max(1.0, self._region_h())
        return (self._top / h, min(1.0, (self._top + self.view_h) / h))
    def yview_moveto(self, f): self._top = f * self._region_h(); self._clamp()
    def yview_scroll(self, n, what):
        self._top += n * float(self.kw.get("yscrollincrement", 16)); self._clamp()
class Text(Widget):
    def __init__(self, parent=None, **kw): super().__init__(parent, **kw); self.text = ""; self.chunks = []
    def delete(self, a, b=None): self.text = ""; self.chunks = []
    def get(self, a, b=None): return self.text + "\n"
    def insert(self, idx, t, tags=()): self.text += t; self.chunks.append((t, tags))
    def tag_configure(self, *a, **k): pass
    def yview_moveto(self, f): pass

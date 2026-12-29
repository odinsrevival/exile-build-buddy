class Font:
    """Text is 8 pixels a character; a line is 1.6 x the point size."""
    def __init__(self, root=None, **kw):
        self.kw = kw
        spec = kw.get("font")
        self.size = spec[1] if isinstance(spec, tuple) and len(spec) > 1 else kw.get("size", 10)
    def measure(self, text): return 8 * len(text)
    def metrics(self, what=None):
        m = {"linespace": int(round(self.size * 1.6)), "ascent": self.size, "descent": self.size // 2}
        return m[what] if what else m

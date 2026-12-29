LOG = []
def showinfo(title, text, **kw): LOG.append(("info", text))
def showwarning(title, text, **kw): LOG.append(("warn", text))
def showerror(title, text, **kw): LOG.append(("error", text))

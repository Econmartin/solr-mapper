"""Checks the stick picture and plain names, with pretend sticks.

Run: python tests/test_picture.py
It never presses a key, contacts the game or touches your own mappings.
"""
import importlib.machinery, importlib.util, os, shutil, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
loader = importlib.machinery.SourceFileLoader("m", os.path.join(ROOT, "solr_mapper.pyw"))
m = importlib.util.module_from_spec(importlib.util.spec_from_loader("m", loader))
loader.exec_module(m)
bad = []


def ck(name, got, want=True):
    print("ok  " if got == want else "FAIL", name, "" if got == want else got)
    if got != want:
        bad.append(name)


class Keys:
    def key(self, k, down): pass
    def wheel(self, a): pass


class Game:
    connected, status, character = False, "", None
    def cancel(self): pass
    def do(self, a, label): pass
    def throttle(self, v): pass


known = [d[0] for d in m.SPOTS.values() if d[0]]
ck("no number is used twice", len(known), len(set(known)))
ck("numbers are real buttons", all(1 <= n <= m.NBUTTONS for n in known))
keys = m.key_table(m.load_json(m.KEYS, []))
tmp = tempfile.mkdtemp()
m.KEYS = os.path.join(tmp, "keys.json")
sticks = {x: m.Stick(x, read=False) for x in "LR"}
for x in sticks.values():
    x.connected = x.seen = True
root = m.tk.Tk()
root.withdraw()
errors = []
root.report_callback_exception = lambda *e: errors.append(repr(e[1]))
a = m.App(root, sticks, Keys(), Game(), keys, m.Store(tmp))
L, pic = sticks["L"], a.pictures["L"]
pic.c.winfo_width, pic.c.winfo_height = lambda: 690, lambda: 644     # the window stays hidden
a.redraw()


def spin(seconds=0.2):
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        time.sleep(0.01)


spin()
shown = {pic.control(p["what"])[0] for p in pic.parts}
want = {f"L:B{n}" for n in range(1, 45)} | {f"L:Hat {d}" for d in m.HATS} | {f"L:{x}" for x in ("X", "Y", "Z", "Rx", "Ry", "Rz")}
ck("every control can be reached on the picture", want - shown, set())
wrong = []
for p in list(pic.parts):
    pic.under = lambda p=p: p
    pic.click()
    control, end = pic.control(p["what"])
    if (a.finding != p["what"]) if control is None else (a.pick != control or end not in (None, a.slot_var.get())):
        wrong.append(p["what"])
ck("clicking a part selects it", wrong, [])

L.axes["X"] = 0.05; spin()
ck("tilting left picks that end", (a.pick, a.slot_var.get()), ("L:X", "low"))
L.axes["X"] = 0.5; spin()
ck("letting go keeps it", (a.pick, a.slot_var.get()), ("L:X", "low"))
L.axes["Rz"] = 0.95; spin()
ck("twisting right picks that end", (a.pick, a.slot_var.get()), ("L:Rz", "high"))
L.axes["Rz"] = 0.5; L.buttons = frozenset({35}); spin()
ck("a button is named", a.title["text"], "Left stick: Left orange button (35)")
ck("and lights up", next(p["look"][0] for p in pic.parts if p["what"] == "orange_left"), m.LIVE)
L.buttons = frozenset(); spin()

a.find_spot("thumb"); L.axes["Y"] = 0.0; spin()
ck("moving the stick doesn't place a button", a.finding, "thumb")
L.axes["Y"] = 0.5; L.buttons = frozenset({28}); spin()
ck("pressing one does", (a.spots["thumb"], a.finding, a.pick), (28, None, "L:B28"))
L.buttons = frozenset(); spin()
a.find_spot("orange_left"); L.buttons = frozenset({39}); spin()
ck("fixing a wrong one swaps the two", (a.spots["orange_left"], a.spots["orange_right"]), (39, 35))
ck("it is remembered", m.Store(tmp).settings["spots"], {"thumb": 28, "orange_left": 39, "orange_right": 35})
L.buttons = frozenset(); spin()

a.select("R:X", "high")
a.assign({"key": "Q"})
ck("an axis can be set straight away", a.store.mapping["R:X"], {"mode": "two", "level": 0.35, "high": {"key": "Q"}})
a.select("L:Z")
a.mode.set("throttle"); a.set_mode()
ck("the lever knows its zero", a.store.mapping["L:Z"].get("invert"), True)
L.axes["Z"] = 1.0
ck("lever back is no throttle", a.engine.throttle_value("L:Z"), 0.0)
a.assign({"key": "Q"})
ck("a throttle isn't replaced by accident", a.store.mapping["L:Z"]["mode"], "throttle")
L.axes["Dial"] = 0.0; spin()
ck("a spare axis shows up when it moves", any(p["what"] == ("Dial", None) for p in pic.parts))
ck("no window errors", errors, [])
a.close()
shutil.rmtree(tmp)
print("FAILED" if bad else "ALL PASSED", bad)
sys.exit(bool(bad))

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
    def __init__(self): self.moved = [0, 0]
    def move(self, dx, dy): self.moved[0] += dx; self.moved[1] += dy


class Game:
    connected, status, character = False, "", None
    def cancel(self): pass
    def do(self, a, label): pass
    def throttle(self, v): pass


known = [d[0] for d in m.SPOTS.values() if d[0]]
ck("no number is used twice", len(known), len(set(known)))
ck("numbers are real buttons", all(k[4:] in m.HATS if k.startswith("Hat ") else 1 <= int(k[1:]) <= m.NBUTTONS for k in known))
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
    if a.pick != control or end not in (None, a.slot_var.get()):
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

L.buttons = frozenset({20, 31}); spin()
L.buttons = frozenset({20, 31, 32}); spin()
ck("pressing an unnumbered button just selects it", a.title["text"], "Left stick: Button 32")
ck("and lights it up", next(p["look"][0] for p in pic.parts if p["what"] == "B32"), m.LIVE)
a.assign({"key": "Q"})
a.name_var.set("Trigger"); a.rename(); spin()
ck("it can be set and named", (a.store.mapping["L:B32"], a.title["text"]), ({"press": {"key": "Q"}}, "Left stick: Trigger: Button 32"))
ck("the list beside the grip uses that name", any("Trigger: Key Q" in pic.c.itemcget(i, "text") for i in pic.lists))
L.buttons = frozenset(); spin()
m.save_json(os.path.join(tmp, "settings.json"), {**a.store.settings, "spots": {"trigger": "B1"}})
ck("an old taught picture is forgotten", "spots" in m.Store(tmp).settings, False)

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

# looking around
a.engine.own["L:Y"] = {"mode": "two", "low": {"key": "W"}}
a.select("L:X", "low")
a.mode.set("mouse"); a.set_mode()
ck("up and down keep what they already do", a.mapping["L:Y"]["mode"], "two")
ck("and it says so", "forward and back doesn't look yet" in a.now["text"])
del a.engine.own["L:Y"], a.engine.own["L:X"]
a.select("L:X", "low")
a.mode.set("mouse"); a.set_mode(); spin()
ck("both directions look", [a.mapping.get(c, {}).get("mode") for c in ("L:X", "L:Y")], ["mouse", "mouse"])
ck("nothing to say when both look", "yet" in a.now["text"], False)
ck("a stick has no throttle choice", (bool(a.modes["throttle"].winfo_manager()), bool(a.modes["mouse"].winfo_manager())), (False, True))
engine, keys_ = a.engine, a.engine.sender
engine.in_front = lambda: True
real_perf, clock = m.time.perf_counter, [100.0]


def look(x, y, front=True):
    """How far the mouse moves in half a second."""
    engine.in_front = lambda: front
    L.axes["X"], L.axes["Y"], keys_.moved = x, y, [0, 0]
    m.time.perf_counter = lambda: clock[0]
    engine.tick()
    keys_.moved = [0, 0]
    for _ in range(50):
        clock[0] += 0.01
        engine.tick()
    m.time.perf_counter = real_perf
    return keys_.moved


a.select("R:X")
engine.start()
ck("still in the middle", look(0.52, 0.49), [0, 0])
right, left, up, down = look(1, 0.5), look(0, 0.5), look(0.5, 0), look(0.5, 1)
ck("right goes right", right[0] > 600 and right[1] == 0)
ck("left mirrors it", abs(left[0] + right[0]) <= 2)
ck("forward looks up", up[1] < -600 and up[0] == 0)
ck("back looks down", down[1] > 600)
ck("a small push is slow", 0 < look(0.65, 0.5)[0] < right[0] / 4)
a.engine.own["L:X"]["speed"] = 2.0
ck("speed doubles it", abs(look(1, 0.5)[0] - 2 * right[0]) <= 3)
a.engine.own["L:X"]["invert"] = True
ck("reverse turns it round", look(1, 0.5)[0] < -600)
ck("only while the game is in front", look(1, 0.5, front=False), [0, 0])
engine.stop()
ck("and not when stopped", look(1, 0.5), [0, 0])
L.axes["X"] = L.axes["Y"] = 0.5

# files
fixed = m.clean_profile({"mapping": {"L:X": {"mode": "throttle", "low": {"key": "A"}}, "L:Z": {"mode": "mouse"}, "L:Rx": {"mode": "mouse", "speed": 99}}})[0]
ck("a stick can't be a throttle", fixed["L:X"]["mode"], "two")
ck("a lever can't look", fixed.get("L:Z", {}).get("mode") != "mouse")
ck("speed stays sensible", fixed["L:Rx"]["speed"], 3.0)
ck("no window errors", errors, [])
a.close()
shutil.rmtree(tmp)
print("FAILED" if bad else "ALL PASSED", bad)
sys.exit(bool(bad))

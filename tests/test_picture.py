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
ck("pressing one does", (a.spots["thumb"], a.finding, a.pick), ("B28", None, "L:B28"))
L.buttons = frozenset(); spin()
a.find_spot("orange_left"); L.buttons = frozenset({39}); spin()
ck("fixing a wrong one swaps the two", (a.spots["orange_left"], a.spots["orange_right"]), ("B39", "B35"))
ck("it is remembered", m.Store(tmp).settings["spots"], {"thumb": "B28", "orange_left": "B39", "orange_right": "B35"})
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

# teaching the picture, one part after another
a.teach(); spin()
ck("it asks for the first part", (a.finding, a.title["text"]), (m.TEACH[0], "Press: Trigger"))
free = [n for n in range(1, 45) if n not in (28, 35, 39)]
for i, spot in enumerate(m.TEACH[:-1]):
    asked = a.finding
    L.buttons = frozenset({free[i]}); spin(0.06)
    if (asked, a.spots[spot]) != (spot, f"B{free[i]}"):
        errors.append(f"teach {spot}: asked {asked}, got {a.spots[spot]}")
    L.buttons = frozenset(); spin(0.06)
ck("then the last", a.finding, m.TEACH[-1])
a.next_lesson(); spin()
ck("skipping the last one ends it", (a.finding, a.lesson), (None, []))
ck("nothing ends up on two parts", len([k for k in a.spots.values() if k]), len({k for k in a.spots.values() if k}))
kept = dict(a.config["spots"])
a.teach(); spin()
ck("there is a way out", bool(a.quit_find.winfo_manager()))
a.stop_finding(); spin()
ck("stopping ends it and keeps the rest", (a.finding, a.lesson, a.config["spots"], bool(a.quit_find.winfo_manager())), (None, [], kept, False))
L.buttons = frozenset({7}); spin(0.06)
ck("later presses only select", (a.pick, a.config["spots"]), ("L:B7", kept))
L.buttons = frozenset(); spin(0.06)

# mistakes while teaching
a.reset_picture(); spin()
ck("reset puts the picture back", (a.config["spots"], a.spots["orange_left"]), ({}, "B35"))
mapping_was = m.json.dumps(a.engine.own)


def press(*n):
    L.buttons = frozenset(n); spin(0.06)


a.teach(); spin()
a.assign({"key": "Q"})
ck("choosing an action can't change what was picked before", m.json.dumps(a.engine.own), mapping_was)
ck("Clear is out of the way", (bool(a.clear_button.winfo_manager()), bool(a.cap.winfo_manager())), (False, False))
press(24); press(24, 25)
ck("a two-stage trigger counts once", (a.spots["trigger"], a.finding), ("B24", m.TEACH[1]))
press(); press(24); press()
ck("the same button again isn't used", (a.spots["trigger"], a.spots["lever_left"], a.finding, "already done" in a.now["text"]), ("B24", None, "lever_left", True))
press(26); press()
ck("the right one carries on", (a.spots["lever_left"], a.finding), ("B26", "lever_right"))
a.back(); spin()
ck("Back undoes the last", (a.spots["lever_left"], a.finding, a.lesson[0]), (None, "lever_left", "lever_right"))
a.skip_part(); a.back(); a.back(); spin()
ck("Back works after a skip, to the start", (a.finding, a.spots["trigger"], len(a.lesson)), ("trigger", None, len(m.TEACH) - 1))
a.stop_finding(); spin()
ck("Clear comes back", bool(a.clear_button.winfo_manager()))

# looking around
a.engine.own["L:Y"] = {"mode": "two", "low": {"key": "W"}}
a.select("L:X", "low")
a.mode.set("mouse"); a.set_mode()
ck("up and down keep what they already do", a.mapping["L:Y"]["mode"], "two")
del a.engine.own["L:Y"], a.engine.own["L:X"]
a.select("L:X", "low")
a.mode.set("mouse"); a.set_mode(); spin()
ck("both directions look", [a.mapping.get(c, {}).get("mode") for c in ("L:X", "L:Y")], ["mouse", "mouse"])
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

"""Checks saving, swapping and sharing mappings, in a temporary folder.

Run: python tests/test_mappings.py
It never presses a key, contacts the game or touches your own mappings.
"""
import base64, importlib.machinery, importlib.util, json, os, shutil, sys, tempfile, time, zlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
loader = importlib.machinery.SourceFileLoader("m", os.path.join(ROOT, "solr_mapper.pyw"))
m = importlib.util.module_from_spec(importlib.util.spec_from_loader("m", loader))
loader.exec_module(m)
bad = []


def ck(name, got, want=True):
    print("ok  " if got == want else "FAIL", name, "" if got == want else got)
    if got != want:
        bad.append(name)


def refused(f):
    try:
        f()
    except ValueError:
        return True
    return False


tmp = tempfile.mkdtemp()
strafe, yaw = "frontier.navigation.decrease_horizontal_strafe", "frontier.navigation.yaw_left"
old = {"mapping": {"L:X": {"mode": "two", "low": {"cmd": strafe}, "level": 0.35}, "L:Z": {"mode": "throttle", "invert": True},
                   "L:B5": {"press": {"cmd": "OpenCreationIndustry"}}}, "names": {"L:B5": "Industry"}, "modules": ["Beacon"], "scopes": "observe,nav"}
m.save_json(os.path.join(tmp, "my_mapping.json"), old)

# the single mapping from older versions
s = m.Store(tmp)
ck("old mapping becomes Main", (s.active, s.mapping, s.names), ("Main", old["mapping"], old["names"]))
ck("settings come over", (s.settings["modules"], s.settings["scopes"]), (["Beacon"], "observe,nav"))
ck("old file is replaced", os.path.exists(os.path.join(tmp, "my_mapping.json")), False)
ck("reopening keeps it", m.Store(tmp).mapping, old["mapping"])
fresh = tempfile.mkdtemp()
ck("a new player gets the usual layout", m.Store(fresh).mapping, m.default_mapping())

# names and files
ck("same name gets a number", s.add("main", {}, {}), "main 2")
ck("unsafe names are cleaned", [m.clean_name(x) for x in ("../../evil", "a:b*c", "CON", "", None, "Mining & ore (1)")],
   ["evil", "abc", "CON mapping", "Mapping", "Mapping", "Mining & ore (1)"])
s.settings["swap"]["R:B1"] = {"press": {"swap": "Main"}}
s.rename("Fighting")
ck("rename moves the file and swap buttons", (os.path.exists(s.path("Fighting")), os.path.exists(s.path("Main")), s.settings["swap"]["R:B1"]["press"]["swap"]), (True, False, "Fighting"))
ck("rename to itself", s.rename("fighting"), "fighting")
ck("after a case change it still loads", sorted(m.Store(tmp).profiles), ["fighting", "main 2"])
s.delete()
ck("delete moves on and drops its swap button", (s.order(), s.active, s.settings["swap"]), (["main 2"], "main 2", {}))
ck("the last mapping can't be deleted", refused(s.delete))
with open(os.path.join(tmp, "mappings", "broken.json"), "w") as f:
    f.write("{oops")
b = m.Store(tmp)
ck("a broken file is skipped, not lost", ("broken" in b.profiles, os.path.exists(b.path("broken")), b.unique("broken")), (False, True, "broken 2"))

# sharing
s.profiles["main 2"].update(mapping=json.loads(json.dumps(old["mapping"])), names={"L:B5": "Indy ✦"})
code = s.code()
name, skipped = s.add_shared("  " + code[:40] + "\n" + code[40:] + " ")
ck("a code brings back the same mapping", (s.profiles[name], skipped), (s.profiles["main 2"], 0))
ck("a code holds nothing about this PC", set(json.loads(zlib.decompress(base64.urlsafe_b64decode(code[6:])))), {"app", "name", "mapping", "names"})
ck("a file works too", s.add_shared(json.dumps(s.bundle()))[1], 0)
for label, text in (("empty", ""), ("chat text", "hello"), ("cut short", code[:-30]), ("wrong json", "[1]"), ("no mapping", '{"mapping": 3}'),
                    ("deep json", "[" * 100000), ("huge", m.CODE + base64.urlsafe_b64encode(zlib.compress(b" " * 50_000_000)).decode())):
    n = len(s.profiles)
    ck("refused: " + label, (refused(lambda: s.add_shared(text)), len(s.profiles)), (True, n))
odd = {"name": "x", "names": {"L:B1": 5, "zz": "a"}, "mapping": {
    "L:B1": {"press": {"key": "ALT-F9"}}, "L:B2": {"press": {"link": "self_destruct"}}, "L:B3": {"press": {"cmd": "a; b"}}, "L:B4": {"press": {"swap": "y"}},
    "L:B99": {"press": {"key": "A"}}, "R:X": {"mode": "two", "low": {"key": "A"}, "high": {"key": ["B"]}, "level": 99}, "R:Y": {"mode": "boom"}, "L:Hat up": "no"}}
ck("only known controls and actions get in", m.clean_profile(odd),
   ({"L:B1": {"press": {"key": "ALT-F9"}}, "R:X": {"low": {"key": "A"}, "mode": "two", "level": 0.9}}, {}, 7))

# swapping while running
class Keys:
    log = []
    def key(self, k, down): self.log.append(("+" if down else "-") + k)
    def wheel(self, a): pass


class Game:
    connected, status, character = False, "", None
    log = []
    def cancel(self): pass
    def do(self, a, label): self.log.append(label)
    def throttle(self, v): self.log.append(round(v, 2))


keys = m.key_table(m.load_json(m.KEYS, []))
m.KEYS = os.path.join(tmp, "keys.json")
m.winsound.MessageBeep = lambda *a: Game.log.append("beep")
two = tempfile.mkdtemp()
st = m.Store(two)
st.settings["swap"].update({"L:B9": {"press": {"swap": ""}}})
st.profiles["Main"]["mapping"] = {"L:B1": {"press": {"key": "A"}}, "L:Z": {"mode": "throttle", "invert": False}}
st.add("Mining", {"L:B1": {"press": {"key": "B"}}, "L:Z": {"mode": "throttle", "invert": False}}, {"L:B1": "Laser"})
sticks = {x: m.Stick(x, read=False) for x in "LR"}
for x in sticks.values():
    x.connected = x.seen = True
root = m.tk.Tk()
root.withdraw()
errors = []
root.report_callback_exception = lambda *e: errors.append(e)
a = m.App(root, sticks, Keys(), Game(), keys, st)
a.engine.in_front = lambda: True


def spin(seconds=0.25):
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        time.sleep(0.01)


def press(*buttons):
    Keys.log.clear()
    sticks["L"].buttons = frozenset(buttons)
    spin()
    return list(Keys.log)


a.toggle()
ck("first mapping", press(1), ["+A"])
ck("swap lets go of held keys", (press(1, 9), st.active), (["-A"], "Mining"))
ck("a held swap button swaps once", (press(1, 9), st.active, Game.log.count("beep")), ([], "Mining", 1))
ck("still running", (a.engine.running, "Running Mining" in a.state["text"]), (True, True))
press()
ck("second mapping", press(1), ["+B"])
press()
ck("throttle waits after a swap", [g for g in Game.log if g != "beep"], [])
press(9); press()
ck("swap button works in both", (st.active, press(1)), ("Main", ["+A"]))
press()
a.toggle()
a.select("L:B2")
a.assign({"swap": "Mining"})
ck("a swap button can be set in the app", (st.settings["swap"]["L:B2"], "L:B2" in st.mapping, "every mapping" in a.now["text"]), ({"press": {"swap": "Mining"}}, False, True))
a.assign({"key": "Z"})
ck("and replaced", ("L:B2" in st.settings["swap"], st.mapping["L:B2"]), (False, {"press": {"key": "Z"}}))
a.clear()
ck("and cleared", "L:B2" in st.mapping, False)
a.select("L:X")
a.assign({"swap": "Mining"})
ck("an axis can't swap", "L:X" in st.settings["swap"], False)
a.use("Mining")
a.select("L:B1")
ck("the window follows the mapping", (a.combo.get(), a.name_var.get(), a.engine.own is st.mapping), ("Mining", "Laser", True))
a.toggle()
a.add_shared(code)
spin(0.1)
ck("adding a shared one stops first", (a.engine.running, "Added" in a.state["text"]), (False, True))
ck("saved to disk", m.Store(two).active, st.active)
ck("no window errors", errors, [])
a.close()
for d in (tmp, fresh, two):
    shutil.rmtree(d)
print("FAILED" if bad else "ALL PASSED", bad)
sys.exit(bool(bad))

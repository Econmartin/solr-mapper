"""Sol-R Mapper: maps two Thrustmaster Sol-R sticks to EVE Frontier controls.

It reads the sticks, then presses the keys the game already uses. A lever can also set the
throttle smoothly through the game's own external-programs link (GHOST PROTOCOL).
It changes no game files. Keys are only sent while EVE Frontier is the window in front.
"""
import base64, collections, ctypes, json, os, re, subprocess, threading, time, winsound, zlib
import tkinter as tk
from ctypes import wintypes as w
from tkinter import filedialog, messagebox, simpledialog, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
KEYS = os.path.join(HERE, "frontier_keys.json")
GHOST = r"C:\CCP\EVE Frontier\stillness\bin64\ghostprotocol.exe"
PROGRAM, SCOPES = "SolRMapper", "observe,nav,ship,cargo,ui"
TITLE = "Sol-R Mapper for EVE Frontier"
GAME_EXE = "exefile.exe"
VID, PIDS = 0x044F, {"L": 0x042A, "R": 0x0422}
NAMES = {"L": "Left stick", "R": "Right stick"}
NBUTTONS = 44
AXES = ["X", "Y", "Z", "Rx", "Ry", "Rz", "Slider", "Dial"]
AXIS_INDEX = {52: "X", 51: "Y", 50: "Z", 47: "Rx", 48: "Ry", 49: "Rz", 46: "Slider", 45: "Dial"}
HATS = ["up", "right", "down", "left"]

# Plain names. For an axis: its name, then its low end and its high end.
AXIS_NAMES = {
    "X": ("Stick tilt, left and right", "Tilt left", "Tilt right"),
    "Y": ("Stick tilt, forward and back", "Tilt forward", "Tilt back"),
    "Rz": ("Stick twist", "Twist left", "Twist right"),
    "Rx": ("Thumbstick, left and right", "Thumbstick left", "Thumbstick right"),
    "Ry": ("Thumbstick, up and down", "Thumbstick up", "Thumbstick down"),
    "Z": ("Throttle lever", "Lever forward", "Lever back"),
    "Slider": ("Spare axis 1", "One end", "Other end"),
    "Dial": ("Spare axis 2", "One end", "Other end"),
}
# Every button on the picture: what the stick sends, and its name. The numbers are the ones printed on the
# Sol-R where it has them. None means the player shows the app which one it is, by pressing it once.
SPOTS = {
    "switch1_up": ("B1", "Switch 1 up"), "switch1_down": ("B2", "Switch 1 down"), "switch2_up": ("B3", "Switch 2 up"), "switch2_down": ("B4", "Switch 2 down"),
    "switch3_up": ("B14", "Switch 3 up"), "switch3_down": ("B15", "Switch 3 down"), "switch4_up": ("B12", "Switch 4 up"), "switch4_down": ("B13", "Switch 4 down"),
    "panel5": ("B5", "Left panel button"), "panel6": ("B6", "Left panel button"), "panel7": ("B7", "Left panel button"), "panel8": ("B8", "Left panel button"),
    "panel16": ("B16", "Right panel button"), "panel17": ("B17", "Right panel button"), "panel18": ("B18", "Right panel button"), "panel19": ("B19", "Right panel button"),
    "dial_a": ("B9", "Dial turn"), "dial_b": ("B10", "Dial turn"), "dial_press": ("B11", "Dial press"),
    "select1": ("B20", "Selector position 1"), "select2": ("B21", "Selector position 2"), "select3": ("B22", "Selector position 3"), "select4": ("B23", "Selector position 4"),
    "hat_up": ("Hat up", "Left hat up"), "hat_right": ("Hat right", "Left hat right"), "hat_down": ("Hat down", "Left hat down"),
    "hat_left": ("Hat left", "Left hat left"), "hat_press": ("B30", "Left hat press"), "thumb": (None, "Thumbstick press"), "orange_left": ("B35", "Left orange button"), "orange_right": ("B39", "Right orange button"),
    "scroll_up": ("B37", "Scroll wheel up"), "scroll_press": ("B36", "Scroll wheel press"), "scroll_down": ("B38", "Scroll wheel down"),
    "rhat_press": ("B40", "Right hat press"), "rhat_up": ("B42", "Right hat up"), "rhat_right": ("B43", "Right hat right"),
    "rhat_down": ("B44", "Right hat down"), "rhat_left": ("B41", "Right hat left"),
    "trigger": (None, "Trigger"), "lever_left": (None, "Front lever left"), "lever_right": (None, "Front lever right"), "pinky": (None, "Pinky button"),
}
# The parts the guided setup asks for, because no number is printed next to them.
TEACH = ("trigger", "lever_left", "lever_right", "pinky", "thumb", "hat_up", "hat_right", "hat_down", "hat_left", "hat_press",
         "rhat_up", "rhat_right", "rhat_down", "rhat_left", "rhat_press")
LEVERS = ("Z", "Slider", "Dial")    # these stay where you put them; the others spring back to the middle
UPRIGHT = ("Y", "Ry")               # these look up and down; the others look left and right
SELECTOR = {"select1", "select2", "select3", "select4"}     # one of these is always on

# ---------------------------------------------------------------- sticks
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
u32 = ctypes.WinDLL("user32", use_last_error=True)
hid = ctypes.WinDLL("hid")
setup = ctypes.WinDLL("setupapi")
INVALID = ctypes.c_void_p(-1).value
VP = ctypes.c_void_p


class GUID(ctypes.Structure):
    _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]


class IFACE(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("guid", GUID), ("flags", w.DWORD), ("res", VP)]


class HIDDATA(ctypes.Structure):
    _fields_ = [("index", w.USHORT), ("res", w.USHORT), ("value", w.ULONG)]


setup.SetupDiGetClassDevsW.restype = VP
setup.SetupDiGetClassDevsW.argtypes = [VP, w.LPCWSTR, VP, w.DWORD]
setup.SetupDiEnumDeviceInterfaces.argtypes = [VP, VP, VP, w.DWORD, VP]
setup.SetupDiGetDeviceInterfaceDetailW.argtypes = [VP, VP, VP, w.DWORD, VP, VP]
setup.SetupDiDestroyDeviceInfoList.argtypes = [VP]
k32.CreateFileW.restype = VP
k32.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, VP, w.DWORD, w.DWORD, VP]
k32.ReadFile.argtypes = [VP, VP, w.DWORD, VP, VP]
k32.CloseHandle.argtypes = [VP]
hid.HidD_GetPreparsedData.argtypes = [VP, VP]
hid.HidD_FreePreparsedData.argtypes = [VP]
hid.HidP_GetData.argtypes = [ctypes.c_int, VP, VP, VP, VP, w.ULONG]


def hid_path(pid):
    """The device path of a connected Thrustmaster stick, or None."""
    guid = GUID()
    hid.HidD_GetHidGuid(ctypes.byref(guid))
    info = setup.SetupDiGetClassDevsW(ctypes.byref(guid), None, None, 0x12)
    if info in (None, INVALID):
        return None
    want = f"vid_{VID:04x}&pid_{pid:04x}"
    try:
        i = 0
        while True:
            face = IFACE()
            face.size = ctypes.sizeof(IFACE)
            if not setup.SetupDiEnumDeviceInterfaces(info, None, ctypes.byref(guid), i, ctypes.byref(face)):
                return None
            i += 1
            buf = ctypes.create_string_buffer(2048)
            ctypes.cast(buf, ctypes.POINTER(w.DWORD))[0] = 8 if ctypes.sizeof(VP) == 8 else 6
            if setup.SetupDiGetDeviceInterfaceDetailW(info, ctypes.byref(face), buf, 2048, None, None):
                path = ctypes.wstring_at(ctypes.addressof(buf) + 4)
                if want in path.lower():
                    return path
    finally:
        setup.SetupDiDestroyDeviceInfoList(info)


class Stick:
    """The live state of one stick, read on its own thread. It reconnects by itself."""

    def __init__(self, side, read=True):
        self.side = side
        self.connected = False
        self.axes = {a: 0.5 for a in AXES}
        self.buttons = frozenset()
        self.hat = None
        self.seen = False
        if read:
            threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while True:
            try:
                path = hid_path(PIDS[self.side])
                if path:
                    self._read(path)
            except OSError:
                pass
            self.connected, self.seen = False, False
            self.buttons, self.hat = frozenset(), None
            time.sleep(1.5)

    def _read(self, path):
        h = k32.CreateFileW(path, 0x80000000, 3, None, 3, 0, None)
        if h in (None, INVALID):
            return
        parsed = VP()
        try:
            if not hid.HidD_GetPreparsedData(h, ctypes.byref(parsed)):
                return
            self.connected = True
            buf, got = ctypes.create_string_buffer(64), w.DWORD()
            while k32.ReadFile(h, buf, 64, ctypes.byref(got), None) and got.value:
                self.decode(parsed, buf, got.value)
        finally:
            if parsed:
                hid.HidD_FreePreparsedData(parsed)
            k32.CloseHandle(h)

    def decode(self, parsed, buf, size):
        data, n = (HIDDATA * 160)(), w.ULONG(160)
        if hid.HidP_GetData(0, data, ctypes.byref(n), parsed, buf, size) != 0x00110000:
            return
        buttons, axes, hat = set(), dict(self.axes), None
        for d in data[:n.value]:
            if d.index < NBUTTONS:
                buttons.add(d.index + 1)
            elif d.index == 44:
                hat = d.value if d.value <= 7 else None
            elif d.index in AXIS_INDEX:
                axes[AXIS_INDEX[d.index]] = (d.value & 0xFFFF) / 65535
        self.axes, self.buttons, self.hat, self.seen = axes, frozenset(buttons), hat, True

    def hat_directions(self):
        h = self.hat
        if h is None:
            return set()
        return {HATS[i] for i, near in enumerate(((7, 0, 1), (1, 2, 3), (3, 4, 5), (5, 6, 7))) if h in near}


# ---------------------------------------------------------------- keys
VK = {"CTRL": 0x11, "ALT": 0x12, "SHIFT": 0x10, "SPACE": 0x20, "ENTER": 0x0D, "ESC": 0x1B, "TAB": 0x09,
      "BACKSPACE": 0x08, "HOME": 0x24, "END": 0x23, "INSERT": 0x2D, "DELETE": 0x2E, "PAGEUP": 0x21,
      "PAGEDOWN": 0x22, "LEFT": 0x25, "UP": 0x26, "RIGHT": 0x27, "DOWN": 0x28, "NUM PLUS": 0x6B,
      "NUM MINUS": 0x6D, "NUM *": 0x6A, "NUM /": 0x6F, "NUM .": 0x6E, "PRINTSCREEN": 0x2C}
VK.update({f"F{i}": 0x6F + i for i in range(1, 25)})
VK.update({f"NUM {i}": 0x60 + i for i in range(10)})
MOUSE = {"MOUSE1": (2, 4, 0), "MOUSE2": (8, 16, 0), "MOUSE3": (32, 64, 0), "MOUSE4": (128, 256, 1), "MOUSE5": (128, 256, 2)}
WHEEL = {"WHEEL UP": 120, "WHEEL DOWN": -120}
MODS = ("CTRL", "ALT", "SHIFT")
EXTENDED = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x6F}


def chord(text):
    """'ALT-SHIFT-Q' -> ['ALT', 'SHIFT', 'Q']; [] when there is a key this app can't press."""
    rest, out = text.upper(), []
    while True:
        for m in MODS:
            if rest.startswith(m + "-") and len(rest) > len(m) + 1:
                out.append(m)
                rest = rest[len(m) + 1:]
                break
        else:
            break
    ok = rest in MOUSE or rest in WHEEL or vk_of(rest)
    return out + [rest] if ok else []


def vk_of(name):
    if name in VK:
        return VK[name]
    if len(name) == 1:
        code = u32.VkKeyScanW(ctypes.c_wchar(name.lower()))
        return code & 0xFF if code != -1 and code & 0xFF != 0xFF else 0
    return 0


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]


class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", w.DWORD), ("u", _U)]


class Sender:
    """Presses and releases real keys and mouse buttons."""

    def _send(self, i):
        u32.SendInput(1, ctypes.byref(i), ctypes.sizeof(INPUT))

    def key(self, name, down):
        i = INPUT()
        if name in MOUSE:
            d, u, data = MOUSE[name]
            i.type, i.mi = 0, MOUSEINPUT(0, 0, data, d if down else u, 0, 0)
        else:
            vk = vk_of(name)
            flags = (0 if down else 2) | (1 if vk in EXTENDED else 0)
            i.type, i.ki = 1, KEYBDINPUT(vk, u32.MapVirtualKeyW(vk, 0), flags, 0, 0)
        self._send(i)

    def move(self, dx, dy):
        i = INPUT()
        i.type, i.mi = 0, MOUSEINPUT(dx, dy, 0, 1, 0, 0)
        self._send(i)

    def wheel(self, amount):
        i = INPUT()
        i.type, i.mi = 0, MOUSEINPUT(0, 0, amount & 0xFFFFFFFF, 0x800, 0, 0)
        self._send(i)


def game_in_front():
    pid = w.DWORD()
    u32.GetWindowThreadProcessId(u32.GetForegroundWindow(), ctypes.byref(pid))
    h = k32.OpenProcess(0x1000, False, pid.value)
    if not h:
        return False
    try:
        buf, n = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
        return bool(k32.QueryFullProcessImageNameW(VP(h), 0, buf, ctypes.byref(n))) and buf.value.lower().endswith("\\" + GAME_EXE)
    finally:
        k32.CloseHandle(VP(h))


# ---------------------------------------------------------------- game link
# Things only the game link can do: name -> (label, command, arguments)
DIRECT = {f"throttle{n}": (f"Throttle to {n}%", "set_throttle", {"fraction": n / 100}) for n in (0, 25, 50, 75, 100)}
DIRECT.update({
    "reverse": ("Full reverse", "set_throttle", {"fraction": -0.25}),
    "assisted": ("Switch to assisted flight", "set_flight_mode", {"assisted": True}),
    "manual": ("Switch to manual flight", "set_flight_mode", {"assisted": False}),
    "stack": ("Stack everything in cargo", "stack_all", {}),
    "lenses": ("Swap worn lenses for fresher ones", "swap_worn_charges", None),
    "space": ("Back to the flight view", "open_view", {"view": "inflight"}),
    "combatlog": ("Open the combat log", "open_view", {"view": "character_sheet", "tab": "combat_log"}),
})
BASIC = ("set_throttle", "set_flight_mode")     # these work without the extra permissions


class Game:
    """The GHOST PROTOCOL link, used for the smooth throttle and to read your shortcuts."""

    def __init__(self):
        self.status = "Not connected"
        self.connected = False
        self.character = None
        self._want = self._sent = None
        self._todo = collections.deque()
        self._wake = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def run(self, args, data=None, timeout=15):
        r = subprocess.run([GHOST] + args, input=data, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, creationflags=0x08000000)
        return r.returncode, r.stdout, r.stderr.strip()

    def characters(self):
        code, out, _ = self.run(["list"])
        return [c["character_name"] for c in json.loads(out)] if code == 0 and out.strip() else []

    def call(self, command, **arguments):
        code, out, err = self.run(["--character", self.character or "", "--program", PROGRAM, "call-json"],
                                  json.dumps({"command": command, "arguments": arguments}))
        if code:
            raise RuntimeError(err[:300] or "the game refused it")
        return json.loads(out)

    def pair(self):
        code, out, err = self.run(["--character", self.character or "", "--program", PROGRAM, "pair", "--scopes", SCOPES], timeout=120)
        if code:
            raise RuntimeError(err[:300] or out[:300] or "pairing was refused")

    def throttle(self, fraction):
        self._want = round(max(0.0, min(1.0, fraction)), 2)
        self._wake.set()

    def do(self, action, label):
        """Queues one press of an action that goes through the link."""
        if not self.connected:
            self.status = "Click Connect to game to use that button"
        elif len(self._todo) < 3:
            if action.get("link") in DIRECT and DIRECT[action["link"]][1] == "set_throttle":
                self._want = None
            self._todo.append((action, label))
            self._wake.set()

    def cancel(self):
        self._todo.clear()
        self._want = self._sent = None

    def modules(self):
        return self.call("list_abilities")["modules"]

    def _run(self, action):
        if "module" in action:
            mine = [m for m in self.modules() if m["name"] == action["module"]]
            if not mine:
                raise RuntimeError("this ship doesn't have one")
            on = [m for m in mine if m["active"]]
            ready = on or [m for m in mine if m["online"]]
            if not ready:
                raise RuntimeError("it's offline")
            for m in ready:
                self.call("deactivate_module" if on else "activate_module", module_id=m["module_id"])
            return "off" if on else "on"
        if "cmd" in action:
            self.call("press_key", name=action["cmd"])
            return "done"
        _, command, arguments = DIRECT[action["link"]]
        if command == "swap_worn_charges":
            racks = [(m, a) for m in self.modules() for a in m["abilities"] if command in a["commands"]]
            ready = [m for m, a in racks if a["usable"]]
            if not ready:
                raise RuntimeError(next((a.get("reason") for _, a in racks if a.get("reason")), None) or "this ship has no lens rack")
            for m in ready:
                self.call(command, module_id=m["module_id"])
        else:
            self.call(command, **arguments)
            if command == "set_throttle":
                self._sent = None
        return "done"

    def _loop(self):
        while True:
            self._wake.wait()
            self._wake.clear()
            while self._todo:
                try:
                    action, label = self._todo.popleft()
                except IndexError:  # cancelled meanwhile
                    break
                try:
                    self.status = f"{label}: {self._run(action)}"
                except Exception as e:
                    denied = "scope_denied" in str(e)
                    self.status = f"{label}: " + ("needs Allow extras" if denied else str(e)[:90])
            want = self._want
            if want is None or want == self._sent or not self.connected:
                continue
            try:
                self.call("set_throttle", fraction=want)
                self._sent, self.status = want, f"Throttle set to {want:.0%}"
            except Exception as e:  # shown to the player; the next lever move tries again
                self.status = f"Throttle refused: {str(e)[:90]}"


# ---------------------------------------------------------------- mapping
def default_mapping():
    def two(low, high):
        return {"mode": "two", "low": {"cmd": low}, "high": {"cmd": high}, "level": 0.35}
    nav = "frontier.navigation."
    return {
        "L:X": two(nav + "decrease_horizontal_strafe", nav + "increase_horizontal_strafe"),
        "L:Y": two(nav + "increase_vertical_strafe", nav + "decrease_vertical_strafe"),
        "L:Rz": two(nav + "roll_left", nav + "roll_right"),
        "R:Z": {"mode": "throttle"},   # does nothing until the player sets its zero
    }


LOOK_SPEED = 1500   # mouse steps a second with the stick pushed all the way, at 100%


class Engine:
    """Turns stick movement into held keys. It has no window, so it can be tested by itself."""

    def __init__(self, sticks, sender, game, keys, mapping, in_front=game_in_front):
        self.sticks, self.sender, self.game, self.keys = sticks, sender, game, keys
        self.own = mapping      # the mapping in use
        self.shared = {}        # swap buttons, which work in every mapping
        self.on_swap = lambda action: None
        self.in_front = in_front
        self.running = False
        self.held = []          # key names held down now, in the order they were pressed
        self.active = set()     # (control, slot) switched on now
        self.waiting = set()    # pushed since before the start, so ignored until let go
        self.start_at = {}      # where each throttle lever was at the start
        self.lever = {}         # the last throttle each lever asked for
        self.look_at, self.look_rest = 0.0, [0.0, 0.0]
        self.lock = threading.Lock()

    def label(self, action):
        """An action's name without its key."""
        if "key" in action:
            return f"Key {action['key']}"
        if "swap" in action:
            return f"Swap to {action['swap']}" if action["swap"] else "Swap to the next mapping"
        if "module" in action:
            return f"{action['module']} on/off"
        if "link" in action:
            return DIRECT.get(action["link"], ("Unknown action",))[0]
        return self.keys.get(action["cmd"], {}).get("label", "An action this game version doesn't have")

    def key_for(self, action):
        if not action or "link" in action or "module" in action or "swap" in action:
            return ""
        return action["key"] if "key" in action else self.keys.get(action.get("cmd"), {}).get("key", "")

    @property
    def mapping(self):
        return {**self.own, **self.shared} if self.shared else self.own

    def swap(self, mapping):
        """Changes to another mapping, even while running. Held controls must be let go first."""
        with self.lock:
            self._hold([])
            self.own = mapping
            self.active, self.waiting = set(), set()
            if self.running:
                self.game.cancel()
                self._rest_levers()
                self.active = set(self._on())
                self.waiting = set(self.active)

    def by_link(self, action):
        """True when an action goes through the game link, not the keyboard."""
        if not action or "key" in action or "swap" in action:
            return False
        if "link" in action or "module" in action:
            return True
        r = self.keys.get(action["cmd"], {})
        return bool(r.get("reviewed")) and not chord(r.get("key") or "")

    def _rest_levers(self):
        """Levers do nothing until they are moved from where they are now."""
        self.start_at = {c: self.sticks[c[0]].axes[c[2:]] for c, m in self.mapping.items() if m.get("mode") == "throttle"}
        self.lever = {}

    def start(self):
        with self.lock:
            self._rest_levers()
            self.active = set(self._on())   # whatever is already pushed waits until it is let go
            self.waiting = set(self.active)
            self.game.cancel()
            self.running = True

    def stop(self):
        with self.lock:
            self.running = False
            self.game.cancel()
            self._hold([])
            self.active = set()

    def throttle_value(self, control):
        v = self.sticks[control[0]].axes[control[2:]]
        v = 1 - v if self.mapping[control].get("invert") else v
        return max(0.0, min(1.0, (v - 0.02) / 0.96))

    def _on(self):
        """Every (control, slot) the player is pushing now."""
        for control, m in list(self.mapping.items()):
            s, name = self.sticks[control[0]], control[2:]
            if not s.connected or not s.seen:
                continue
            if name.startswith("B"):
                if int(name[1:]) in s.buttons:
                    yield control, "press"
            elif name.startswith("Hat "):
                if name[4:] in s.hat_directions():
                    yield control, "press"
            elif m.get("mode") == "two":
                v = s.axes[name] * 2 - 1
                for slot, x in (("low", -v), ("high", v)):
                    level = m.get("level", 0.35) - (0.06 if (control, slot) in self.active else 0)
                    if x > level:
                        yield control, slot

    def tick(self):
        with self.lock:
            if not self.running:
                return
            if not self.in_front():
                self._hold([])
                self.active = set()
                self.waiting = set(self._on())
                return
            on = set(self._on())
            self.waiting &= on
            fresh, self.active = on - self.active, on
            want = []
            for control, slot in sorted(on - self.waiting):
                action = self.mapping[control].get(slot)
                if action and "swap" in action:
                    if (control, slot) in fresh:
                        self.on_swap(action)
                    continue
                if self.by_link(action):
                    if (control, slot) in fresh:
                        self.game.do(action, self.label(action))
                        if DIRECT.get(action.get("link"), ("", ""))[1] == "set_throttle":
                            self._rest_levers()
                    continue
                keys = chord(self.key_for(action))
                if keys and keys[-1] in WHEEL:
                    if (control, slot) in fresh:
                        self._wheel(keys)
                    continue
                want += [k for k in keys if k not in want]
            self._hold(want)
            self._look()
            for control, m in self.mapping.items():
                s = self.sticks[control[0]]
                if m.get("mode") != "throttle" or "invert" not in m or not s.seen:
                    continue
                at, now = self.start_at.get(control), s.axes[control[2:]]
                if at is None:
                    self.start_at[control] = now
                elif at == "moved" or abs(now - at) > 0.03:
                    self.start_at[control] = "moved"
                    v, last = self.throttle_value(control), self.lever.get(control)
                    if last is None or abs(v - last) >= 0.015 or (v != last and v in (0.0, 1.0)):
                        self.lever[control] = v
                        self.game.throttle(v)

    def _look(self):
        """Moves the mouse for the axes set to look around: the further they're pushed, the faster."""
        now = time.perf_counter()
        passed, self.look_at = min(0.05, now - self.look_at), now
        for control, m in self.mapping.items():
            s, axis = self.sticks[control[0]], control[2:]
            if m.get("mode") != "mouse" or not s.connected or not s.seen:
                continue
            v = s.axes[axis] * 2 - 1
            push = max(0.0, (abs(v) - 0.08) / 0.92) ** 1.7     # still in the middle, gentle near it
            step = push * LOOK_SPEED * m.get("speed", 1.0) * passed
            self.look_rest[axis in UPRIGHT] += -step if (v < 0) != bool(m.get("invert")) else step
        dx, dy = (int(r) for r in self.look_rest)
        if dx or dy:
            self.look_rest = [self.look_rest[0] - dx, self.look_rest[1] - dy]
            self.sender.move(dx, dy)

    def _hold(self, want):
        for k in sorted((k for k in self.held if k not in want), key=lambda k: k in MODS):
            self.sender.key(k, False)
        new = [k for k in want if k not in self.held]
        for k in sorted(new, key=lambda k: k not in MODS):
            self.sender.key(k, True)
        self.held = [k for k in self.held if k in want] + new

    def _wheel(self, keys):
        mods = [m for m in keys[:-1] if m not in self.held]
        for m in mods:
            self.sender.key(m, True)
        self.sender.wheel(WHEEL[keys[-1]])
        for m in reversed(mods):
            self.sender.key(m, False)


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, data):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def key_table(rows):
    return {r["name"]: r for r in rows}


# ---------------------------------------------------------------- saved mappings
CONTROL = re.compile(r"[LR]:(B([1-9]|[1-3]\d|4[0-4])|Hat (up|right|down|left)|" + "|".join(AXES) + ")")
CODE = "SOLR1:"
MAX_SHARE = 200_000     # far bigger than any real mapping


def clean_action(a):
    """An action from a file or code, kept only if it is one this app can do."""
    if not isinstance(a, dict):
        return None
    key, cmd, link, module = (a.get(k) if isinstance(a.get(k), str) else "" for k in ("key", "cmd", "link", "module"))
    if key and len(key) < 40 and chord(key):
        return {"key": key.upper()}
    if re.fullmatch(r"[\w.]{1,100}", cmd):
        return {"cmd": cmd}
    if link in DIRECT:
        return {"link": link}
    return {"module": module} if 0 < len(module) < 80 else None


def clean_profile(data):
    """(mapping, names, how many controls were left out). Raises ValueError if it isn't a mapping at all."""
    if not isinstance(data, dict) or not isinstance(data.get("mapping"), dict):
        raise ValueError("that isn't a Sol-R mapping")
    mapping, skipped = {}, 0
    for control, m in data["mapping"].items():
        axis = control[2:] in AXES
        if not CONTROL.fullmatch(control) or not isinstance(m, dict):
            skipped += 1
            continue
        entry = {s: clean_action(m[s]) for s in (("low", "high") if axis else ("press",)) if s in m}
        bad = [s for s, a in entry.items() if not a]
        for s in bad:
            del entry[s]
        if axis and m.get("mode") in ("two", "throttle", "mouse"):
            entry["mode"] = m["mode"]
            if (m["mode"] == "throttle") != (control[2:] in LEVERS) and m["mode"] != "two":
                entry["mode"] = "two"       # a stick can't be a throttle, and a lever can't look around
            if isinstance(m.get("speed"), (int, float)):
                entry["speed"] = min(3.0, max(0.1, float(m["speed"])))
            if isinstance(m.get("level"), (int, float)):
                entry["level"] = min(0.9, max(0.1, float(m["level"])))
            if isinstance(m.get("invert"), bool):
                entry["invert"] = m["invert"]
        elif axis or not entry:
            skipped += 1
            continue
        skipped += bool(bad)
        mapping[control] = entry
    names = data.get("names") if isinstance(data.get("names"), dict) else {}
    names = {c: n[:40] for c, n in names.items() if CONTROL.fullmatch(c) and isinstance(n, str) and n.strip()}
    return mapping, names, skipped


def clean_name(text):
    """A mapping's name, safe to use as a file name."""
    text = re.sub(r"[^\w \-&'()+]", "", str(text or "")).strip()[:40].strip()
    if re.fullmatch(r"(con|prn|aux|nul|com\d|lpt\d)", text, re.I):
        text += " mapping"
    return text or "Mapping"


class Store:
    """Your mappings, one file each in the mappings folder, and this PC's settings."""

    def __init__(self, folder=HERE):
        self.folder, self.dir = folder, os.path.join(folder, "mappings")
        self.settings = load_json(os.path.join(folder, "settings.json"), {})
        self.settings.setdefault("swap", {})
        self.settings.setdefault("spots", {})   # buttons the player placed on the picture
        self.profiles = {}
        os.makedirs(self.dir, exist_ok=True)
        for f in os.listdir(self.dir):
            if f.lower().endswith(".json"):
                try:
                    mapping, names, _ = clean_profile(load_json(os.path.join(self.dir, f), None))
                    self.profiles[f[:-5]] = {"mapping": mapping, "names": names}
                except ValueError:      # left alone, so nothing is lost
                    pass
        if not self.profiles:
            self._first_run()
        if self.settings.get("profile") not in self.profiles:
            self.settings["profile"] = self.order()[0]

    def _first_run(self):
        """Brings in the single mapping that older versions saved, or starts with the usual layout."""
        old = os.path.join(self.folder, "my_mapping.json")
        data = load_json(old, None)
        name = self.unique("Main")
        if data:
            mapping, names, _ = clean_profile(data)
            self.settings.update({k: data[k] for k in ("modules", "scopes") if k in data})
        else:
            mapping, names = default_mapping(), {}
        self.profiles[name] = {"mapping": mapping, "names": names}
        self.settings["profile"] = name
        self.save()
        if data and load_json(self.path(name), {}).get("mapping") == data["mapping"]:
            os.remove(old)      # only once the new file holds the same mapping

    def path(self, name):
        return os.path.join(self.dir, name + ".json")

    def order(self):
        return sorted(self.profiles, key=str.casefold)

    @property
    def active(self):
        return self.settings["profile"]

    @property
    def mapping(self):
        return self.profiles[self.active]["mapping"]

    @property
    def names(self):
        return self.profiles[self.active]["names"]

    def bundle(self, name=None):
        name = name or self.active
        return {"app": "solr-mapper", "name": name, **self.profiles[name]}

    def save(self):
        save_json(self.path(self.active), self.bundle())
        save_json(os.path.join(self.folder, "settings.json"), self.settings)

    def unique(self, name, but=None):
        """The name, with a number added when another mapping has it."""
        name = base = clean_name(name)
        taken = {n.casefold() for n in self.profiles if n != but}
        n = 2
        while name.casefold() in taken or (os.path.exists(self.path(name)) and name.casefold() != (but or "").casefold()):
            name, n = f"{base} {n}", n + 1
        return name

    def add(self, name, mapping, names):
        name = self.unique(name)
        self.profiles[name] = json.loads(json.dumps({"mapping": mapping, "names": names}))
        save_json(self.path(name), self.bundle(name))
        return name

    def rename(self, new):
        old, new = self.active, self.unique(new, but=self.active)
        if new != old:
            os.replace(self.path(old), self.path(new))
            self.profiles[new] = self.profiles.pop(old)
            self.settings["profile"] = new
            for m in self.settings["swap"].values():
                if m["press"]["swap"] == old:
                    m["press"]["swap"] = new
            self.save()
        return new

    def delete(self):
        name, order = self.active, self.order()
        if len(order) < 2:
            raise ValueError("this is your only mapping")
        os.remove(self.path(name))
        del self.profiles[name]
        for c in [c for c, m in self.settings["swap"].items() if m["press"]["swap"] == name]:
            del self.settings["swap"][c]
        self.settings["profile"] = self.after(name, order)
        self.save()

    def after(self, name, order=None):
        order = order or self.order()
        return order[(order.index(name) + 1) % len(order)]

    def code(self):
        """The mapping in use as text that can be pasted into a chat."""
        raw = json.dumps(self.bundle(), separators=(",", ":"), ensure_ascii=False).encode()
        return CODE + base64.urlsafe_b64encode(zlib.compress(raw, 9)).decode()

    def add_shared(self, text, fallback="Shared"):
        """Adds a mapping from a share code or a shared file's text. Returns (name, controls left out)."""
        text = text.strip()
        try:
            if text.startswith(CODE):
                unzip = zlib.decompressobj()
                raw = unzip.decompress(base64.urlsafe_b64decode("".join(text[len(CODE):].split())), MAX_SHARE)
                if unzip.unconsumed_tail:
                    raise ValueError
                text = raw.decode()
            if len(text) > MAX_SHARE:
                raise ValueError
            data = json.loads(text)
        except (ValueError, zlib.error, RecursionError):
            raise ValueError("that isn't a Sol-R mapping, or part of it is missing") from None
        mapping, names, skipped = clean_profile(data)
        return self.add(data.get("name") or fallback, mapping, names), skipped


# ---------------------------------------------------------------- window
BG, PANEL, TILE, LINE = "#0b0b0b", "#141311", "#211f1c", "#45413a"
TEXT, DIM, MAPPED, LIVE, PICK = "#fafae5", "#a8a496", "#70290f", "#ff4700", "#fafae5"
BODY, BOLD, MONO = "Bahnschrift", "Bahnschrift SemiBold", "Cascadia Mono SemiBold"
CATEGORY = {"manual_flight": "Manual flight", "assisted_flight": "Assisted flight", "combat": "Combat", "navigation": "Navigation",
            "modules": "Modules", "casting": "Casting", "scanner": "Scanner", "general": "General", "window": "Windows",
            "broadcasts": "Fleet", "window_management": "Window layout"}
EXTRA = [("Mouse: left click", {"key": "MOUSE1"}), ("Mouse: right click", {"key": "MOUSE2"}), ("Mouse: middle click", {"key": "MOUSE3"})]


class Picture:
    """A drawing of one stick. It shows what is pressed, and clicking a part selects it."""
    W, H = 600, 560

    def __init__(self, app, parent, side):
        self.app, self.side, self.over, self.parts, self.s = app, side, None, [], 1
        self.c = tk.Canvas(parent, width=690, height=644, bg=PANEL, highlightthickness=0)
        self.c.bind("<Configure>", lambda e: self.draw())
        self.c.bind("<Motion>", lambda e: self.hover())
        self.c.bind("<Leave>", lambda e: setattr(self, "over", None))
        self.c.bind("<Button-1>", lambda e: self.click())

    # drawing, in the picture's own 600 by 560 units
    def at(self, *xy):
        return [v * self.s + (self.ox if i % 2 == 0 else self.oy) for i, v in enumerate(xy)]

    def text(self, x, y, text, size=9, **k):
        return self.c.create_text(*self.at(x, y), text=text, font=(BODY, max(6, round(size * self.s * 0.92))), **{"fill": DIM, **k})

    def body(self, *xy, smooth=False, fill="#2b2925"):
        self.c.create_polygon(*self.at(*xy), fill=fill, outline=LINE, width=2, smooth=smooth)

    def part(self, what, shape, text="", tx=None, ty=None, size=9):
        """Adds something you can press. what is a spot's name, a control such as 'Hat up', or (axis, end)."""
        tag = f"part{len(self.parts)}"
        self.c.itemconfig(shape, tags=(tag, "part"), width=2)
        label = self.text(tx, ty, text, size, fill=TEXT, tags=(tag, "part")) if tx is not None else None
        self.parts.append({"what": what, "shape": shape, "label": label, "look": None})

    def box(self, what, x0, y0, x1, y1, text="", size=9):
        self.part(what, self.c.create_rectangle(*self.at(x0, y0, x1, y1)), text, (x0 + x1) / 2, (y0 + y1) / 2, size)

    def oval(self, what, x, y, r, text="", size=9):
        self.part(what, self.c.create_oval(*self.at(x - r, y - r, x + r, y + r)), text, x, y, size)

    def pad(self, x, y, r, up, right, down, left):
        """Four wedges, one for each direction."""
        for what, start, sign, dx, dy in ((up, 45, "\u25b2", 0, -1), (right, -45, "\u25b6", 1, 0), (down, 225, "\u25bc", 0, 1), (left, 135, "\u25c0", -1, 0)):
            arc = self.c.create_arc(*self.at(x - r, y - r, x + r, y + r), start=start, extent=90, style="pieslice")
            self.part(what, arc, sign, x + dx * r * 0.76, y + dy * r * 0.76, r * 0.2)

    def draw(self):
        c, w_, h_ = self.c, self.c.winfo_width(), self.c.winfo_height()
        if w_ < 50:
            return
        self.s = min(w_ / self.W, h_ / self.H)
        self.ox, self.oy = (w_ - self.W * self.s) / 2, (h_ - self.H * self.s) / 2
        c.delete("all")
        self.parts = []
        # the base, the grip and its head
        self.body(48, 312, 552, 312, 590, 350, 590, 470, 562, 500, 38, 500, 10, 470, 10, 350)
        self.body(262, 168, 338, 168, 334, 322, 266, 322)
        c.create_oval(*self.at(238, 300, 362, 340), fill="#2b2925", outline=LINE, width=2)
        self.body(176, 8, 424, 8, 456, 40, 452, 96, 388, 178, 212, 178, 148, 96, 144, 40)
        # on the head
        self.pad(206, 62, 40, "hat_up", "hat_right", "hat_down", "hat_left")
        self.oval("hat_press", 206, 62, 15)
        self.pad(300, 58, 42, ("Ry", "low"), ("Rx", "high"), ("Ry", "high"), ("Rx", "low"))
        self.oval("thumb", 300, 58, 17)
        self.knob = self.parts[-1]
        self.pad(394, 62, 40, "rhat_up", "rhat_right", "rhat_down", "rhat_left")
        self.oval("rhat_press", 394, 62, 15)
        self.oval("orange_left", 240, 130, 17, "35")
        self.oval("orange_right", 360, 130, 17, "39")
        self.box("scroll_up", 282, 106, 318, 126, "\u25b2")
        self.box("scroll_press", 282, 128, 318, 148, "36", 8)
        self.box("scroll_down", 282, 150, 318, 170, "\u25bc")
        # the front of the grip, which the picture can't show
        self.text(70, 16, "FRONT OF THE GRIP", 8)
        self.box("lever_left", 12, 28, 68, 54, "\u25c0 Lever", 8)
        self.box("lever_right", 72, 28, 128, 54, "Lever \u25b6", 8)
        self.box("trigger", 12, 60, 128, 98, "Trigger")
        self.box("pinky", 12, 104, 128, 130, "Pinky button", 8)
        # the whole stick
        self.text(528, 16, "TILT THE STICK", 8)
        self.pad(528, 82, 56, ("Y", "low"), ("X", "high"), ("Y", "high"), ("X", "low"))
        self.dot = c.create_oval(0, 0, 1, 1, fill=TEXT, outline=BG, state="disabled")
        self.box(("Rz", "low"), 466, 154, 526, 182, "\u25c0 Twist", 8)
        self.box(("Rz", "high"), 530, 154, 590, 182, "Twist \u25b6", 8)
        self.twist = c.create_line(0, 0, 1, 1, fill=TEXT, width=3, state="disabled")
        # switches and buttons on the base
        for x, name, up, down in ((30, "switch1", 1, 2), (98, "switch2", 3, 4), (446, "switch3", 14, 15), (514, "switch4", 12, 13)):
            self.box(name + "_up", x, 324, x + 56, 344, f"\u25b2 {up}", 8)
            self.box(name + "_down", x, 346, x + 56, 366, f"\u25bc {down}", 8)
        for n, x, y in ((5, 30, 376), (6, 98, 376), (7, 30, 404), (8, 98, 404), (17, 446, 376), (16, 514, 376), (19, 446, 404), (18, 514, 404)):
            self.box(f"panel{n}", x, y, x + 56, y + 24, str(n))
        self.box("dial_a", 30, 440, 66, 476, "9")
        self.oval("dial_press", 92, 458, 20, "11")
        self.box("dial_b", 118, 440, 154, 476, "10")
        for i, x in enumerate((446, 478, 510, 542)):
            self.box(f"select{i + 1}", x, 444, x + 28, 472, str(20 + i))
        # the throttle lever
        self.part(("Z", None), c.create_rectangle(*self.at(252, 350, 348, 490)))
        self.lever = c.create_rectangle(0, 0, 1, 1, fill=LIVE, outline="", state="disabled")
        self.lever_text = self.text(300, 362, "", 9, fill=TEXT, state="disabled")
        self.lists = [self.text(x, 188, "", 7, anchor="nw", fill=DIM, justify="left") for x in (12, 350)]
        self.info = self.text(300, 514, "", 10, fill=TEXT, width=580 * self.s)
        # anything the picture has no place for
        chips = [k for k in [f"B{n}" for n in range(1, NBUTTONS + 1)] + ["Hat " + d for d in HATS] if k not in self.app.spots.values()]
        chips += [(a, None) for a in ("Slider", "Dial") if a in self.app.moved or f"{self.side}:{a}" in self.app.mapping]
        if chips:
            self.text(8, 544, "Not placed:", 8, anchor="w")
        for i, what in enumerate(chips[:14]):
            self.box(what, 96 + i * 36, 532, 128 + i * 36, 556, (what[1:] if what[0] == "B" else what[4:]) if isinstance(what, str) else what[0], 7)
        self.update()

    # what each part means
    def control(self, what):
        """(control, end) for a part; the control is None for a button nobody has placed yet."""
        if isinstance(what, tuple):
            return f"{self.side}:{what[0]}", what[1]
        if what in SPOTS:
            key = self.app.spots.get(what)
            return (f"{self.side}:{key}" if key else None), None
        return f"{self.side}:{what}", None

    def pressed(self, what):
        s = self.app.sticks[self.side]
        if isinstance(what, tuple):
            return what[1] is not None and s.connected and (s.axes[what[0]] < 0.33 if what[1] == "low" else s.axes[what[0]] > 0.67)
        what = self.app.spots.get(what) if what in SPOTS else what
        if not what:
            return False
        return what[4:] in s.hat_directions() if what.startswith("Hat") else int(what[1:]) in s.buttons

    def is_set(self, control, end):
        m = self.app.mapping.get(control, {})
        return bool(m) and (end is None or m.get("mode") == "mouse" or (m.get("mode") == "two" and bool(m.get(end))))

    def update(self):
        if not self.parts:
            return
        app, c, live = self.app, self.c, None
        for p in self.parts:
            control, end = self.control(p["what"])
            on = self.pressed(p["what"])
            picked = control == app.pick and end in (None, app.slot_var.get()) or (control is None and app.finding == p["what"])
            fill = LIVE if on else MAPPED if self.is_set(control, end) else TILE
            look = (fill, BG if on else TEXT, PICK if picked else LIVE if p is self.over else LINE, control is None)
            if on and p["what"] not in SELECTOR:
                live = p
            if p["look"] != look:
                p["look"] = look
                c.itemconfig(p["shape"], fill=look[0], outline=look[2])
                if picked:
                    c.tag_raise(p["shape"])
                    if p["label"]:
                        c.tag_raise(p["label"])
                if p["label"]:
                    c.itemconfig(p["label"], fill=look[1])
                if p["what"] in ("thumb", "hat_press", "rhat_press"):
                    c.itemconfig(p["label"], text="?" if control is None else "")
        a = app.sticks[self.side].axes
        x, y = 300 + (a["Rx"] - 0.5) * 34, 58 + (a["Ry"] - 0.5) * 34
        c.coords(self.knob["shape"], *self.at(x - 17, y - 17, x + 17, y + 17))
        c.coords(self.knob["label"], *self.at(x, y))
        for i in (self.knob["shape"], self.knob["label"]):
            c.tag_raise(i)
        x, y = 528 + (a["X"] - 0.5) * 76, 82 + (a["Y"] - 0.5) * 76
        c.coords(self.dot, *self.at(x - 7, y - 7, x + 7, y + 7))
        c.tag_raise(self.dot)
        x = 466 + a["Rz"] * 124
        c.coords(self.twist, *self.at(x, 150, x, 186))
        c.tag_raise(self.twist)
        y = 376 + a["Z"] * 92
        c.coords(self.lever, *self.at(260, y, 340, y + 16))
        z = f"{self.side}:Z"
        m = app.mapping.get(z, {})
        c.tag_raise(self.lever)
        c.tag_raise(self.lever_text)
        c.itemconfig(self.lever_text, text=f"Throttle {app.engine.throttle_value(z):.0%}" if m.get("mode") == "throttle" else "Lever")
        self.show_lists()
        show = self.over or live
        c.itemconfig(self.info, text=self.describe(show["what"]) if show else "Press something on the stick, or click it here", fill=TEXT if show else DIM)

    def show_lists(self):
        """What this stick does, written beside the grip."""
        app, lines = self.app, []
        short = lambda a: app.engine.label(a) if len(app.engine.label(a)) < 22 else app.engine.label(a)[:20] + "..."
        for a, (_, low, high) in AXIS_NAMES.items():
            m = app.mapping.get(f"{self.side}:{a}", {})
            if m.get("mode") == "throttle":
                lines.append("Lever: Throttle" if a == "Z" else f"{AXIS_NAMES[a][0]}: Throttle")
            elif m.get("mode") == "mouse":
                line = f"{AXIS_NAMES[a][0].split(',')[0]}: Look around"
                lines += [line] if line not in lines else []
            elif m.get("mode") == "two":
                lines += [f"{name}: {short(m[end])}" for end, name in (("low", low), ("high", high)) if m.get(end)]
        rest = [c for c in app.mapping if c[0] == self.side and c[2:] not in AXES]
        for control in sorted(rest, key=lambda c: (c[2] == "B", int(c[3:]) if c[2] == "B" else 0)):
            spot = app.spot_of(control)
            name = SPOTS[spot][1] if spot and not spot.startswith("panel") else app.control_name(control).split(": ")[-1].replace("Left panel button", "Button").replace("Right panel button", "Button")
            lines.append(f"{name}: {short(app.mapping[control].get('press'))}" if app.mapping[control].get("press") else name)
        if len(lines) > 16:
            lines[15:] = [f"and {len(lines) - 15} more"]
        for item, part in zip(self.lists, (lines[:8], lines[8:])):
            self.c.itemconfig(item, text="\n".join(part))

    def describe(self, what):
        control, end = self.control(what)
        if control is None:
            return f"{SPOTS[what][1]}: click here, then press it on the stick"
        m = self.app.mapping.get(control, {})
        if end:
            name, does = AXIS_NAMES[what[0]][1 if end == "low" else 2], m.get(end) if m.get("mode") == "two" else None
            if m.get("mode") == "mouse":
                return f"{name}: looks around"
            return f"{name}: {self.app.action_name(does)}"
        return f"{self.app.control_name(control)}: {self.app.summary(control) or 'nothing'}"

    def under(self):
        tags = self.c.gettags("current")
        return next((self.parts[int(g[4:])] for g in tags if g.startswith("part") and g[4:].isdigit()), None)

    def hover(self):
        self.over = self.under()
        self.c.config(cursor="hand2" if self.over else "")

    def click(self):
        p = self.under()
        if p:
            control, end = self.control(p["what"])
            if control is None:
                self.app.find_spot(p["what"], self.side)
            else:
                self.app.select(control, end)


class App:
    def __init__(self, root, sticks, sender, game, keys, store):
        self.root, self.sticks, self.game, self.store, self.config = root, sticks, game, store, store.settings
        self.engine = Engine(sticks, sender, game, keys, store.mapping)
        self.engine.shared = store.settings["swap"]
        self.swaps = collections.deque()
        self.engine.on_swap = self.swaps.append
        self.pick, self.capturing, self.messages = "L:X", False, []
        self.lesson = []        # parts the guided setup still has to ask for
        self.steps = []         # what the guided setup has done, so Back can undo it: (part, what was pressed, the picture before)
        self.held_from = None   # the press just used, ignored until it is let go: (stick, key)
        self.note = ""          # why the last press wasn't used
        self.finding = None     # the part of the picture waiting for its button to be pressed
        self.moved = set()      # spare axes that turned out to do something
        self.pushed = {s: {} for s in sticks}
        self.last_axes = {s: dict(sticks[s].axes) for s in sticks}
        self.last_buttons = {s: frozenset() for s in sticks}
        root.title(TITLE)
        root.configure(bg=BG)
        root.minsize(1080, 820)
        try:
            root.iconbitmap(default=os.path.join(HERE, "solr-mapper.ico"))
        except tk.TclError:     # only the icon is missing
            pass
        root.protocol("WM_DELETE_WINDOW", self.close)
        self._style()
        self._build()
        self.select("L:X")
        threading.Thread(target=self._pump, daemon=True).start()
        self.refresh()

    def _style(self):
        st = ttk.Style()
        st.theme_use("clam")
        st.configure(".", background=PANEL, foreground=TEXT, fieldbackground=TILE, font=(BODY, 10), bordercolor=LINE,
                     lightcolor=TILE, darkcolor=TILE, troughcolor=PANEL, insertcolor=TEXT, focuscolor=LINE)
        st.configure("TButton", background=TILE, padding=(12, 6), relief="flat")
        st.map("TButton", background=[("active", LINE)], foreground=[("disabled", DIM)])
        for name, color, over in (("Go", LIVE, "#ff6a30"), ("Stop", TEXT, "#ffffff")):
            st.configure(f"{name}.TButton", background=color, foreground=BG, font=(MONO, 11), bordercolor=color, lightcolor=color, darkcolor=color, padding=(20, 7))
            st.map(f"{name}.TButton", background=[("active", over)])
        st.configure("Vertical.TScrollbar", background=LINE, arrowcolor=TEXT, bordercolor=PANEL, lightcolor=LINE, darkcolor=LINE)
        st.map("Vertical.TScrollbar", background=[("active", LIVE)])
        st.configure("TRadiobutton", indicatorbackground=TILE, indicatorforeground=TILE, upperbordercolor=DIM, lowerbordercolor=DIM)
        st.map("TRadiobutton", background=[("active", PANEL)], indicatorbackground=[("selected", LIVE)], indicatorforeground=[("selected", LIVE)])
        st.configure("TMenubutton", background=TILE, padding=(12, 6), relief="flat", arrowcolor=TEXT)
        st.map("TMenubutton", background=[("active", LINE)])
        st.configure("TCombobox", arrowcolor=TEXT, background=TILE, selectbackground=TILE, selectforeground=TEXT)
        st.map("TCombobox", fieldbackground=[("readonly", TILE)], background=[("active", LINE)])
        for what, value in (("background", TILE), ("foreground", TEXT), ("selectBackground", LIVE), ("selectForeground", BG), ("font", (BODY, 11))):
            self.root.option_add("*TCombobox*Listbox." + what, value)
        self.root.update_idletasks()
        try:  # a dark title bar to match
            top = VP(u32.GetAncestor(VP(self.root.winfo_id()), 2))
            for what, value in ((20, 1), (35, 0x0B0B0B)):
                ctypes.windll.dwmapi.DwmSetWindowAttribute(top, what, ctypes.byref(ctypes.c_int(value)), 4)
        except (AttributeError, OSError):
            pass

    def panel(self, parent):
        """A dark plate with a thin edge and orange corner marks."""
        f = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        for size in ({"width": 14, "height": 2}, {"width": 2, "height": 14}):
            tk.Frame(f, bg=LIVE).place(x=0, y=0, **size)
            tk.Frame(f, bg=LIVE).place(relx=1, rely=1, anchor="se", **size)
        return f

    def label(self, parent, text="", **k):
        k = {"bg": parent["bg"], "fg": TEXT, "font": (BODY, 10), "anchor": "w", **k}
        return tk.Label(parent, text=text, **k)

    def _build(self):
        head = tk.Frame(self.root, bg=BG)
        head.pack(fill="x", padx=16, pady=(14, 0))
        self.label(head, "SOL-R // MAPPER", font=(MONO, 17)).pack(side="left")
        self.label(head, "EVE FRONTIER", font=(MONO, 9), fg=LIVE).pack(side="left", padx=12, pady=(7, 0))
        self._menu(head, "Share", (("Copy a share code", self.copy_code), ("Add from a copied code", self.paste_code), None,
                                   ("Save to a file...", self.save_file), ("Add from a file...", self.open_file)))
        self._menu(head, "Manage", (("New, empty", self.new_mapping), ("New, copied from this one", lambda: self.new_mapping(copy=True)), None,
                                    ("Rename...", self.rename_mapping), ("Delete...", self.delete_mapping), None,
                                    ("Teach the picture my buttons", self.teach), ("Reset the picture", self.reset_picture)))
        self.combo = ttk.Combobox(head, state="readonly", width=24, font=(BODY, 11))
        self.combo.pack(side="right", padx=(8, 0), ipady=3)
        self.combo.bind("<<ComboboxSelected>>", lambda e: self.use(self.combo.get()))
        self.combo.bind("<MouseWheel>", lambda e: "break")      # scrolling past it must not swap mappings
        self.label(head, "Mapping", fg=DIM).pack(side="right")
        self.show_mappings()
        tk.Frame(self.root, bg=LINE, height=1).pack(fill="x", padx=16, pady=(8, 0))
        top = tk.Frame(self.root, bg=BG)
        top.pack(fill="x", padx=16, pady=(10, 10))
        self.go = ttk.Button(top, text="Start", style="Go.TButton", command=self.toggle)
        self.go.pack(side="left")
        self.state = self.label(top, "", font=(BODY, 11))
        self.state.pack(side="left", padx=14)
        self.link = ttk.Button(top, text="Connect to game", command=self.connect)
        self.link.pack(side="right")
        self.link_text = self.label(top, "", fg=DIM)
        self.link_text.pack(side="right", padx=12)

        self.edit = self.panel(self.root)
        self.edit.pack(side="bottom", fill="both", padx=16, pady=(8, 16))
        mid = tk.Frame(self.root, bg=BG)
        mid.pack(fill="both", expand=True, padx=16)
        self.pictures, self.heads = {}, {}
        for col, side in enumerate("LR"):
            mid.columnconfigure(col, weight=1, uniform="s")
            mid.rowconfigure(0, weight=1)
            self._stick(mid, side).grid(row=0, column=col, sticky="nsew", padx=(0, 6) if col == 0 else (6, 0))
        self._editor()
        for p in self.pictures.values():
            p.draw()

    def _menu(self, parent, text, items):
        b = ttk.Menubutton(parent, text=text)
        m = tk.Menu(b, tearoff=0, bg=TILE, fg=TEXT, activebackground=LIVE, activeforeground=BG, bd=0, font=(BODY, 10))
        for i in items:
            m.add_separator() if i is None else m.add_command(label=i[0], command=i[1])
        b["menu"] = m
        b.pack(side="right", padx=(8, 0))

    def _stick(self, parent, side):
        f = self.panel(parent)
        self.heads[side] = self.label(f, NAMES[side], font=(MONO, 11))
        self.heads[side].pack(fill="x", padx=12, pady=(10, 4))
        self.pictures[side] = Picture(self, f, side)
        self.pictures[side].c.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        return f

    @property
    def spots(self):
        """What the stick sends for each part of the picture, such as B35 or Hat up."""
        mine = self.config["spots"]
        return {s: mine.get(s, d[0]) for s, d in SPOTS.items()}

    def redraw(self):
        for p in self.pictures.values():
            p.draw()

    def teach(self):
        """Asks for each part without a printed number, one after another."""
        self.lesson, self.steps, self.note = list(TEACH), [], ""
        self.find_spot(self.lesson.pop(0), keep=True)

    def skip_part(self):
        self.steps.append((self.finding, None, dict(self.config["spots"])))
        self.next_lesson()

    def back(self):
        """Undoes the last part and asks for it again."""
        if self.steps and self.finding:
            spot, _, before = self.steps.pop()
            self.config["spots"] = before
            self.store.save()
            self.lesson.insert(0, self.finding)
            self.note = ""
            self.find_spot(spot, keep=True)
            self.redraw()

    def reset_picture(self):
        """Forgets everything taught. Mappings aren't touched."""
        self.config["spots"] = {}
        self.store.save()
        self.select(self.pick)
        self.redraw()
        self.tell("The picture is back to how it started. Your mappings haven't changed.")

    def next_lesson(self):
        if self.lesson:
            self.find_spot(self.lesson.pop(0), keep=True)
        else:
            self.finding = None
            self.show()
            self.tell("All done. The picture now matches your sticks.")

    def stop_finding(self):
        """Leaves the guided setup. Parts already pressed stay as they are."""
        if self.finding:
            self.select(self.pick)
            self.tell("Stopped. The parts you pressed are saved.")

    def find_spot(self, spot, side=None, keep=False):
        """Waits for the player to press the real button for a part of the picture."""
        self.engine.stop()
        self.capturing, self.finding = False, spot
        if not keep:
            self.lesson, self.steps, self.note = [], [], ""
        self.messages.clear()
        self.show()

    def place(self, spot, key):
        """Links a part of the picture to what the stick sends. Whatever had that gets this part's old one."""
        spots = self.spots
        old, other = spots[spot], next((s for s, k in spots.items() if k == key and s != spot), None)
        self.config["spots"][spot] = key
        if other:
            self.config["spots"][other] = old
        self.finding = None
        self.redraw()

    def _editor(self):
        e = self.edit
        left = tk.Frame(e, bg=PANEL)
        left.pack(side="left", fill="both", expand=True, padx=14, pady=12)
        self.title = self.label(left, "", font=(BOLD, 12))
        self.title.pack(fill="x")
        row = tk.Frame(left, bg=PANEL)
        row.pack(fill="x", pady=(6, 4))
        self.label(row, "My name for it").pack(side="left")
        self.name_var = tk.StringVar()
        n = ttk.Entry(row, textvariable=self.name_var, width=28)
        n.pack(side="left", padx=8)
        n.bind("<KeyRelease>", lambda ev: self.rename())
        self.axis_box = tk.Frame(left, bg=PANEL)
        self.mode = tk.StringVar(value="none")
        r = tk.Frame(self.axis_box, bg=PANEL)
        r.pack(fill="x")
        self.modes = {}
        for v, t in (("none", "Not used"), ("two", "An action each way"), ("mouse", "Look around"), ("throttle", "Smooth throttle")):
            self.modes[v] = ttk.Radiobutton(r, text=t, value=v, variable=self.mode, command=self.set_mode)
        self.look_box = tk.Frame(self.axis_box, bg=PANEL)
        self.label(self.look_box, "How fast it looks, %").pack(side="left")
        self.speed = tk.Scale(self.look_box, from_=10, to=300, orient="horizontal", bg=PANEL, fg=TEXT, troughcolor=TILE, highlightthickness=0, length=170, command=self.set_speed)
        self.speed.pack(side="left", padx=8)
        self.reverse = tk.BooleanVar()
        ttk.Checkbutton(self.look_box, text="Reverse this direction", variable=self.reverse, command=self.set_reverse).pack(side="left", padx=8)
        self.two_box = tk.Frame(self.axis_box, bg=PANEL)
        self.slot_var = tk.StringVar(value="low")
        self.slot_buttons = {}
        for v in ("low", "high"):
            b = ttk.Radiobutton(self.two_box, value=v, variable=self.slot_var, command=self.show)
            b.pack(anchor="w", pady=1)
            self.slot_buttons[v] = b
        lv = tk.Frame(self.two_box, bg=PANEL)
        lv.pack(fill="x", pady=(4, 0))
        self.label(lv, "How far to push before it switches on").pack(side="left")
        self.level = tk.Scale(lv, from_=10, to=90, orient="horizontal", bg=PANEL, fg=TEXT, troughcolor=TILE, highlightthickness=0, length=170, command=self.set_level)
        self.level.pack(side="left", padx=8)
        self.thr_box = tk.Frame(self.axis_box, bg=PANEL)
        ttk.Button(self.thr_box, text="The lever is at zero now", command=self.set_zero).pack(anchor="w", pady=(2, 4))
        self.thr_text = self.label(self.thr_box, "")
        self.thr_text.pack(fill="x")
        self.now = self.label(left, "", fg=LIVE, justify="left", wraplength=470)
        self.now.pack(fill="x", pady=(6, 6))
        bt = tk.Frame(left, bg=PANEL)
        bt.pack(fill="x")
        self.back_button = ttk.Button(bt, text="Back", command=self.back)
        self.cap = ttk.Button(bt, text="Use a key I press", command=self.capture)
        self.cap.pack(side="left")
        self.clear_button = ttk.Button(bt, text="Clear", command=self.clear)
        self.skip = ttk.Button(bt, text="Skip this one", command=self.skip_part)
        self.quit_find = ttk.Button(bt, text="Stop (Esc)", command=self.stop_finding)
        self.fix = ttk.Button(bt, text="Picture wrong?", command=lambda: self.find_spot(self.spot_of(self.pick)))
        self.warn = self.label(left, "", fg=DIM, justify="left", wraplength=470)
        self.warn.pack(fill="x", pady=(8, 0))

        right = tk.Frame(e, bg=PANEL)
        right.pack(side="right", fill="both", expand=True, padx=14, pady=12)
        s = tk.Frame(right, bg=PANEL)
        s.pack(fill="x")
        self.label(s, "Find an action").pack(side="left")
        self.find = tk.StringVar()
        self.find.trace_add("write", lambda *a: self.fill())
        ttk.Entry(s, textvariable=self.find).pack(side="left", fill="x", expand=True, padx=8)
        box = tk.Frame(right, bg=PANEL)
        box.pack(fill="both", expand=True, pady=(8, 0))
        self.list = tk.Listbox(box, height=11, bg=TILE, fg=TEXT, selectbackground=LIVE, selectforeground=BG, highlightthickness=0, bd=0, font=(BODY, 10), activestyle="none", exportselection=False)
        sb = ttk.Scrollbar(box, command=self.list.yview)
        self.list.configure(yscrollcommand=sb.set)
        self.list.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.list.bind("<<ListboxSelect>>", self.choose)
        self.root.bind("<KeyPress>", self.key_down, add=True)
        self.root.bind("<Escape>", lambda ev: self.stop_finding(), add=True)
        self.fill()

    # ---- your mappings
    def show_mappings(self):
        self.combo.config(values=self.store.order())
        self.combo.set(self.store.active)
        self.combo.selection_clear()

    def use(self, name):
        """Makes a mapping the one in use, without stopping if it's running."""
        self.config["profile"] = name
        self.engine.swap(self.store.mapping)
        self.show_mappings()
        self.fill()
        self.save()
        self.root.focus_set()

    def swap_from_stick(self, action):
        name = action["swap"] or self.store.after(self.store.active)
        if name in self.store.profiles and name != self.store.active:
            self.use(name)
            winsound.MessageBeep(winsound.MB_ICONASTERISK)      # heard over the game, so you know it worked

    def tell(self, text):
        self.messages.append(text)

    def ask_name(self, title, start=""):
        return (simpledialog.askstring(title, "Name for this mapping:", initialvalue=start, parent=self.root) or "").strip()

    def new_mapping(self, copy=False):
        name = self.ask_name("New mapping", f"{self.store.active} copy" if copy else "")
        if name:
            self.engine.stop()
            self.use(self.store.add(name, self.store.mapping if copy else {}, self.store.names if copy else {}))
            self.tell(f"{self.store.active} is ready to set up.")

    def rename_mapping(self):
        name = self.ask_name("Rename mapping", self.store.active)
        if name:
            self.use(self.store.rename(name))

    def delete_mapping(self):
        name = self.store.active
        if len(self.store.profiles) < 2:
            self.engine.stop()
            self.tell("This is your only mapping, so it can't be deleted.")
        elif messagebox.askyesno("Delete mapping", f"Delete {name}? This can't be undone.", icon="warning", default="no", parent=self.root):
            self.engine.stop()
            self.store.delete()
            self.use(self.store.active)
            self.tell(f"Deleted {name}.")

    def copy_code(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.store.code())
        self.engine.stop()
        self.tell(f"Copied {self.store.active} as a code. Paste it anywhere.")

    def paste_code(self):
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            text = ""
        self.add_shared(text)

    def save_file(self):
        path = filedialog.asksaveasfilename(parent=self.root, title="Save mapping to share", initialfile=self.store.active + ".json",
                                            defaultextension=".json", filetypes=[("Sol-R mapping", "*.json")])
        if path:
            save_json(path, self.store.bundle())
            self.engine.stop()
            self.tell(f"Saved {os.path.basename(path)}.")

    def open_file(self):
        path = filedialog.askopenfilename(parent=self.root, title="Add a shared mapping", filetypes=[("Sol-R mapping", "*.json"), ("All files", "*.*")])
        if path:
            try:
                with open(path, encoding="utf-8-sig") as f:
                    text = f.read(MAX_SHARE + 1)
            except (OSError, ValueError):
                text = ""
            self.add_shared(text, os.path.splitext(os.path.basename(path))[0])

    def add_shared(self, text, fallback="Shared"):
        """Adds someone's mapping and stops, so it can be looked over before it presses anything."""
        self.engine.stop()
        try:
            name, skipped = self.store.add_shared(text, fallback)
        except ValueError as e:
            self.tell(f"Nothing added: {e}.")
            return
        self.use(name)
        self.tell(f"Added {name}. Look it over, then Start." + (f" Left out {skipped} it can't use." if skipped else ""))

    # ---- what the mapping says
    @property
    def mapping(self):
        return self.engine.mapping

    def control_name(self, control):
        name = self.store.names.get(control)
        c = control[2:]
        if c in AXES:
            base = AXIS_NAMES[c][0]
        else:
            spot, number = self.spot_of(control), f" ({c[1:]})" if c[0] == "B" else ""
            base = f"{SPOTS[spot][1]}{number}" if spot else f"Button {c[1:]}" if number else c
        return f"{name}: {base}" if name else base

    def spot_of(self, control):
        """The part of the picture a button control is, if it has been placed."""
        return next((s for s, k in self.spots.items() if control[2:] == k), None)

    def action_name(self, action):
        if not action:
            return "nothing"
        if "key" in action:
            return f"key {action['key']}"
        name = self.engine.label(action)
        if "swap" in action:
            return f"{name} (this button does it in every mapping)"
        if self.engine.by_link(action):
            return f"{name} (through the game link)"
        return f"{name} ({self.engine.key_for(action) or 'no key set in the game'})"

    def advice(self, action):
        """What the player must do before an action can work, if anything."""
        if not action or "key" in action or "swap" in action:
            return ""
        if not self.engine.by_link(action):
            return "" if self.engine.key_for(action) else "\nGive it a key in the game's shortcut settings, then click Refresh from game."
        if not self.game.connected:
            return "\nClick Connect to game to use it."
        basic = "link" in action and DIRECT.get(action["link"], ("", ""))[1] in BASIC
        return "" if basic or self.config.get("scopes") == SCOPES else "\nClick Allow extras to use it."

    def summary(self, control):
        m = self.mapping.get(control)
        if not m:
            return ""
        if m.get("mode") == "mouse":
            return "Looks around"
        if m.get("mode") == "throttle":
            return f"Throttle {self.engine.throttle_value(control):.0%}" if "invert" in m else "Throttle: click here to set its zero"
        short = lambda a: self.action_name(a).split(" (")[0]
        if m.get("mode") == "two":
            return f"{short(m.get('low'))}  /  {short(m.get('high'))}"
        return short(m.get("press"))

    # ---- editing
    def select(self, control, end=None):
        self.pick = control
        if end:
            self.slot_var.set(end)
        self.capturing, self.finding, self.lesson = False, None, []
        self.messages.clear()
        self.show()

    def is_lever(self):
        return self.pick[2:] in LEVERS

    def is_axis(self):
        return self.pick[2:] in AXES

    def show(self):
        m = self.mapping.get(self.pick, {})
        self.title.config(text=f"Press: {SPOTS[self.finding][1]}" if self.finding else f"{NAMES[self.pick[0]]}: {self.control_name(self.pick)}")
        self.fix.pack_forget()
        for b in (self.cap, self.clear_button, self.back_button, self.skip, self.quit_find):
            b.pack_forget()
        if not self.finding:    # these would change whatever was picked before
            self.cap.pack(side="left")
            self.clear_button.pack(side="left", padx=8)
        elif self.steps:
            self.back_button.pack(side="left", padx=(0, 8))
        if self.finding and (self.lesson or self.finding == TEACH[-1]):
            self.skip.pack(side="left", padx=(0, 8))
        if self.finding:
            self.quit_find.pack(side="left")
        if self.spot_of(self.pick) and not self.finding:
            self.fix.pack(side="left")
        if self.name_var.get() != self.store.names.get(self.pick, ""):
            self.name_var.set(self.store.names.get(self.pick, ""))
        for f in (self.axis_box, self.two_box, self.thr_box, self.look_box, *self.modes.values()):
            f.pack_forget()
        if self.is_axis() and not self.finding:
            mode = m.get("mode", "none")
            self.mode.set(mode)
            for v in ("none", "two", "throttle" if self.pick[2:] in LEVERS else "mouse"):
                self.modes[v].pack(side="left", padx=(0, 14))
            self.axis_box.pack(fill="x", pady=(4, 0), before=self.now)
            if mode == "two":
                self.two_box.pack(fill="x", pady=(4, 0))
                for s, t in zip(("low", "high"), AXIS_NAMES[self.pick[2:]][1:]):
                    self.slot_buttons[s].config(text=f"{t}: {self.action_name(m.get(s))}")
                self.level.set(round(m.get("level", 0.35) * 100))
            elif mode == "throttle":
                self.thr_box.pack(fill="x", pady=(4, 0))
            elif mode == "mouse":
                self.look_box.pack(fill="x", pady=(4, 0))
                self.speed.set(round(m.get("speed", 1.0) * 100))
                self.reverse.set(bool(m.get("invert")))
            end = m.get(self.slot_var.get())
            way = AXIS_NAMES[self.pick[2:]][1 if self.slot_var.get() == "low" else 2]
            text = {"none": f"{way}: choose an action from the list.", "two": f"{way}: {self.action_name(end)}" + self.advice(end),
                    "mouse": "Moves the view like a mouse does. Push further to look faster.",
                    "throttle": "The lever sets your speed through the game link. It waits until you move it."}[mode]
        else:
            text = f"Does: {self.action_name(m.get('press'))}" + self.advice(m.get("press"))
        self.now.config(text="Press the key you want now..." if self.capturing else
                        (self.note or "Press this on either stick now, and the picture will remember it.")
                        + (f" {len(self.lesson)} more after this." if self.lesson else "") if self.finding else text)
        keys = [chord(self.engine.key_for(a)) for x in self.mapping.values() for a in (x.get("low"), x.get("high"), x.get("press")) if a]
        mods, plain = {k for c in keys for k in c[:-1]}, any(len(c) == 1 and c[0] not in MODS for c in keys)
        self.warn.config(text=f"Some of your actions hold {' and '.join(sorted(mods))}, which changes what your other keys do while it's held. "
                              "Giving those actions a single key in the game's shortcut settings avoids that." if mods and plain else "")

    def save(self):
        self.store.save()
        self.show()

    def rename(self):
        if self.finding:
            return
        v = self.name_var.get().strip()
        if v:
            self.store.names[self.pick] = v
        else:
            self.store.names.pop(self.pick, None)
        self.save()

    def change(self, fn):
        was = self.engine.running
        if was:
            self.engine.stop()
        fn()
        self.save()
        if was:
            self.engine.start()

    def set_mode(self):
        def go():
            old = self.engine.own.pop(self.pick, {})
            if self.mode.get() != "none":
                self.engine.own[self.pick] = {**old, "mode": self.mode.get()}
                if self.mode.get() == "throttle" and self.pick[2:] == "Z":
                    self.engine.own[self.pick].setdefault("invert", True)   # the Sol-R's lever is at zero when it's back
                pair = {"X": "Y", "Y": "X", "Rx": "Ry", "Ry": "Rx"}.get(self.pick[2:])
                if self.mode.get() == "mouse" and pair:     # looking needs both directions
                    self.engine.own.setdefault(f"{self.pick[0]}:{pair}", {"mode": "mouse"})
        self.change(go)

    def set_speed(self, v):
        m = self.mapping.get(self.pick, {})
        if m.get("mode") == "mouse" and abs(m.get("speed", 1.0) * 100 - float(v)) > 0.5:
            for control, other in self.engine.own.items():     # one speed for the whole stick
                if other.get("mode") == "mouse" and control[0] == self.pick[0]:
                    other["speed"] = float(v) / 100
            self.store.save()

    def set_reverse(self):
        self.change(lambda: self.mapping[self.pick].update(invert=self.reverse.get()))

    def set_level(self, v):
        m = self.mapping.get(self.pick)
        if m and m.get("mode") == "two" and abs(m.get("level", 0.35) * 100 - float(v)) > 0.5:
            m["level"] = float(v) / 100
            self.store.save()

    def set_zero(self):
        at = self.sticks[self.pick[0]].axes[self.pick[2:]]
        if 0.1 < at < 0.9:
            self.now.config(text="Pull the lever all the way back first, then click again.")
        else:
            self.change(lambda: self.mapping[self.pick].update(invert=at > 0.5))

    def assign(self, action):
        if self.finding:
            self.now.config(text="Click Stop first, then choose what this does.")
            return
        if "swap" in action:
            if self.is_axis():
                self.now.config(text="Choose a button or hat direction for swapping mappings.")
            else:
                self.change(lambda: self.config["swap"].__setitem__(self.pick, {"press": action}))
        elif not self.is_axis():
            def go():
                self.config["swap"].pop(self.pick, None)
                self.engine.own[self.pick] = {"press": action}
            self.change(go)
        elif self.mapping.get(self.pick, {}).get("mode") in ("throttle", "mouse"):
            self.now.config(text=("This is your throttle." if self.is_lever() else "This looks around.") + " Choose \"An action each way\" first if you want to change that.")
        else:
            def go():
                m = self.engine.own.setdefault(self.pick, {"mode": "two", "level": 0.35})
                m[self.slot_var.get()] = action
            self.change(go)

    def clear(self):
        def go():
            m = self.mapping.get(self.pick, {})
            if self.is_axis() and m.get("mode") == "two":
                m.pop(self.slot_var.get(), None)
            else:
                if not self.config["swap"].pop(self.pick, None):
                    self.engine.own.pop(self.pick, None)
        self.change(go)

    def fill(self):
        words = self.find.get().lower().split()
        rows, later = [], []
        for r in self.engine.keys.values():
            action, name = {"cmd": r["name"]}, r["label"].replace("Broadcast: ", "", 1)
            if self.engine.by_link(action):
                rows.append((f"{CATEGORY.get(r['category'], r['category'])}: {name}   [no key needed]", action))
            elif r["key"]:
                rows.append((f"{CATEGORY.get(r['category'], r['category'])}: {name}   [{r['key']}]", action))
            else:
                later.append((f"Needs a key set in the game: {r['label']}", action))
        order = list(CATEGORY.values())
        rows.sort(key=lambda r: (order.index(r[0].split(":")[0]) if r[0].split(":")[0] in order else 99, r[0]))
        extra = [(f"My ship: {n} on/off", {"module": n}) for n in self.config.get("modules", [])]
        if len(self.store.profiles) > 1:
            extra.append(("Swap: to the next mapping", {"swap": ""}))
            extra += [(f"Swap: to {n}", {"swap": n}) for n in self.store.order()]
        extra += [(f"Direct: {v[0]}", {"link": k}) for k, v in DIRECT.items()]
        self.rows = [r for r in extra + rows + EXTRA + sorted(later, key=lambda r: r[0]) if all(x in r[0].lower() for x in words)]
        self.list.delete(0, "end")
        for i, r in enumerate(self.rows):
            self.list.insert("end", "  " + r[0])
            if r in later:
                self.list.itemconfig(i, fg=DIM)

    def choose(self, _):
        s = self.list.curselection()
        if s:
            self.assign(self.rows[s[0]][1])

    def capture(self):
        self.capturing = True
        self.cap.focus_set()
        self.show()

    def key_down(self, ev):
        if not self.capturing or ev.keysym in ("Control_L", "Control_R", "Alt_L", "Alt_R", "Shift_L", "Shift_R"):
            return None
        special = {v: k for k, v in VK.items() if k not in MODS}
        name = special.get(ev.keycode)
        if not name:
            c = u32.MapVirtualKeyW(ev.keycode, 2) & 0x7FFF
            name = chr(c).upper() if c else ""
        down = lambda vk: u32.GetAsyncKeyState(vk) & 0x8000
        text = "-".join([m for m in MODS if down(VK[m])] + [name])
        self.capturing = False
        if name and chord(text):
            self.assign({"key": text})
        else:
            self.now.config(text="That key can't be used. Try another.")
        return "break"

    # ---- running
    def toggle(self):
        if self.engine.running:
            self.engine.stop()
        else:
            self.capturing = False
            self.engine.start()

    def _pump(self):
        while True:
            try:
                self.engine.tick()
            except Exception as e:  # never leave keys held down
                self.engine.stop()
                self.messages.append(f"Stopped because of an error: {e}")
            time.sleep(0.01)

    def connect(self, ask=True):
        self.link.state(["disabled"])

        def go():
            g = self.game
            try:
                names = g.characters()
                if not names:
                    raise RuntimeError("EVE Frontier isn't running, or no character is logged in")
                g.character = names[0]
                refused = ""
                if ask and self.config.get("scopes") != SCOPES:
                    refused = self._ask_game()
                try:
                    rows = g.call("list_keys")
                except RuntimeError:
                    if not ask or refused or self._ask_game():
                        raise
                    rows = g.call("list_keys")
                rows = next(v for v in rows.values() if isinstance(v, list))
                try:
                    found = {m["name"] for m in g.modules() if not m["slot_mode"]
                             and any("activate_module" in a["commands"] for a in m["abilities"])}
                except RuntimeError:    # no ship right now: keep the last list
                    found = None
                g.connected = True
                g.status = f"Extras not allowed: {refused[:70]}" if refused else f"Connected as {g.character}"
                self.news = (rows, sorted(found) if found is not None else None)
            except Exception as e:
                g.connected = False
                g.status = str(e)[:110] if ask else "Not connected: the smooth throttle needs this"
        threading.Thread(target=go, daemon=True).start()

    def _ask_game(self):
        """Asks for the player's Allow in the game. Returns the reason when it's refused."""
        self.game.status = "Click Allow in the game..."
        try:
            self.game.pair()
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            return str(e) or "refused"
        self.allowed = True
        return ""

    news, allowed = None, False

    def refresh(self):
        if self.news:
            (rows, found), self.news = self.news, None
            self.engine.keys = key_table(rows)
            save_json(KEYS, rows)
            if found is not None:
                self.config["modules"] = found
            if self.allowed:
                self.config["scopes"] = SCOPES
            self.fill()
            self.save()
        while self.swaps:
            self.swap_from_stick(self.swaps.popleft())
        run = self.engine.running
        front = run and self.engine.in_front()
        self.go.config(text="Stop" if run else "Start", style="Stop.TButton" if run else "Go.TButton")
        held = " + ".join(self.engine.held)
        self.state.config(text=self.messages[-1] if self.messages and not run else
                          "Stopped. Move or press something on a stick to set it up." if not run else
                          "Paused: click into EVE Frontier" if not front else f"Running {self.store.active}{': holding ' + held if held else ''}")
        self.link_text.config(text=self.game.status[:70])
        self.link.config(text="Connect to game" if not self.game.connected else "Refresh from game" if self.config.get("scopes") == SCOPES else "Allow extras")
        if not self.game.status.startswith("Click Allow"):
            self.link.state(["!disabled"])
        for side, s in self.sticks.items():
            self.heads[side].config(text=NAMES[side].upper() + ("" if s.connected else ": NOT CONNECTED"), fg=TEXT if s.connected else LIVE)
            if not run and not self.capturing:
                self._follow(side, s, s.hat_directions())
            self.pictures[side].update()
        if self.is_axis() and self.mapping.get(self.pick, {}).get("mode") == "throttle":
            self.thr_text.config(text=f"The lever is at {self.engine.throttle_value(self.pick):.0%} throttle." if "invert" in self.mapping[self.pick]
                                 else "Pull the lever all the way back, then click the button. It stays off until you do.")
        self.root.after(40, self.refresh)

    def _follow(self, side, s, hats):
        """Selects whatever the player presses or moves on a stick."""
        now = s.buttons | {"Hat " + d for d in hats}
        new = now - self.last_buttons[side]
        self.last_buttons[side] = now
        if not s.seen:
            return
        if side not in getattr(self, "settled", set()):
            self.settled = getattr(self, "settled", set()) | {side}
            self.last_axes[side] = dict(s.axes)
            return
        if self.held_from and self.held_from[0] == side and self.held_from[1] not in now:
            self.held_from = None
        if self.finding and self.held_from:
            return      # one squeeze can press several buttons, as a two-stage trigger does
        if self.finding:
            keys = sorted((n if isinstance(n, str) else f"B{n}") for n in new)
            keys = [k for k in keys if k[0] == "B"] or (keys if len(keys) == 1 else [])     # not between two hat directions
            if keys:
                spot = self.finding
                self.held_from = (side, int(keys[0][1:]) if keys[0][0] == "B" else keys[0])
                used = next((s for s, k, _ in self.steps if k == keys[0]), None)
                if used:
                    self.note = f"That was the {SPOTS[used][1].lower()}, which is already done. Press the one named above, or click Skip or Back."
                    self.show()
                    return
                self.steps.append((spot, keys[0], dict(self.config["spots"])))
                self.note = ""
                self.place(spot, keys[0])
                self.store.save()
                if self.lesson or spot == TEACH[-1] and self.skip.winfo_manager():
                    self.next_lesson()
                else:
                    self.select(f"{side}:{keys[0]}")
                    self.tell(f"Got it: {SPOTS[spot][1]}.")
            return
        if new:
            n = next(iter(new))
            self.select(f"{side}:{n if isinstance(n, str) else f'B{n}'}")
        for a, v in s.axes.items():
            far = abs(v - self.last_axes[side][a]) > 0.3
            if far:
                self.last_axes[side][a] = v
            if a in ("Slider", "Dial") and far and a not in self.moved:
                self.moved.add(a)
                self.redraw()
            if a == "Z" or a in ("Slider", "Dial"):
                if far and self.pick != f"{side}:{a}":
                    self.select(f"{side}:{a}")
                continue
            end = "low" if v < 0.25 else "high" if v > 0.75 else None
            if end and end != self.pushed[side].get(a):
                self.select(f"{side}:{a}", end)
            self.pushed[side][a] = end

    def close(self):
        self.engine.stop()
        self.root.destroy()


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SolRMapper")     # its own taskbar button, not Python's
    except (AttributeError, OSError):
        pass
    if u32.FindWindowW(None, TITLE):    # two copies would press everything twice
        u32.MessageBoxW(None, "Sol-R Mapper is already open. Close that window first, then start it again.", TITLE, 0x40)
        return
    root = tk.Tk()
    app = App(root, {s: Stick(s) for s in "LR"}, Sender(), Game(), key_table(load_json(KEYS, [])), Store())
    app.connect(ask=False)
    root.mainloop()


if __name__ == "__main__":
    main()

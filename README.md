# Sol-R Mapper for EVE Frontier

Fly EVE Frontier with a pair of Thrustmaster Sol-R sticks. See both sticks on screen, press any button, choose what it
does, and fly.

![The mapper, showing both sticks and what each control does](docs/mapper.png)

EVE Frontier has a built-in profile for the right Sol-R stick only, so the left one does nothing in the game. This app
reads both sticks, presses the game's own shortcuts for you, and uses the game's external-programs link, GHOST PROTOCOL,
for things a key can't do, such as a smooth throttle.

This is a fan project, not made or endorsed by CCP or Thrustmaster.

## Features

- **Live picture of both sticks.** Whatever you press lights up, and a list beside each grip shows what's set.
- **Any game shortcut or key** on any button, hat, tilt, twist or thumbstick.
- **Smooth throttle** from the lever.
- **Look around** with a stick or thumbstick, with its own speed.
- **Over 60 actions that need no key**, such as locking the nearest ship, mining what's ahead, docking, refuelling
  and ship power.
- **Any module by name**, and your own groups of modules, on one button.
- **Several mappings**, and a stick button to swap between them while you fly.
- **Share a mapping** as a short code to paste in a chat.
- **Works alongside your keyboard and mouse**, and only while EVE Frontier is the window in front.

## Get started

You need Windows, [Python 3](https://www.python.org/downloads/) and EVE Frontier. There is nothing else to install.

1. On this page, click **Code > Download ZIP** and unzip it, or clone the repo.
2. Plug in both sticks and double-click `SolR-Mapper.bat`.
3. With EVE Frontier running, click **Connect to game**, then **Allow** in the game. This is for the throttle and
   modules, and it also reads your own shortcuts. You can end it any time in the game's settings, under GHOST PROTOCOL.
4. Pick a mapping at the top, click **Start**, then click into the game.

If the game isn't in `C:\CCP\EVE Frontier`, change the `GHOST` path near the top of `solr_mapper.pyw`.

## Set a control

1. Click **Stop** if the mapper is running.
2. Press or move it on the stick, or click it on the picture.
3. Click an action in the list. Type in **Find an action** to narrow it down, or click **Use a key I press**.

It saves as you go. **Clear** removes what's set, and **My name for it** gives a control a name you'll recognise.

The numbers match the ones printed on the Sol-R. Buttons without one, such as the trigger, light up under **Other
buttons** when you press them.

Tilts, twists, thumbsticks and levers can do one of these:

| Choice | What it does |
|---|---|
| **An action each way** | One action for each direction, such as strafe left and strafe right |
| **Look around** | Moves the view like a mouse. Click into space first, so the game holds the mouse |
| **Smooth throttle** | Levers only. The lever sets your speed |

## Good to know

- **The game steers with the right stick by itself**, and already uses some of its buttons. Anything you add there
  happens as well as what the game does. The game's **Stick layout: Swapped** setting doesn't affect the Sol-R.
- **To steer with the left stick**, turn off **Enable Gamepad** in the game, then map everything on the right stick here.
- **Actions marked "Needs a key set in the game"** have no shortcut yet. Give them one in the game's settings, then click
  **Refresh from game**.
- **ALT clashes.** Strafe and roll use ALT by default, which changes what other held keys do. If two controls get in each
  other's way, give those actions a single key in the game.

## Actions with no key

These go through GHOST PROTOCOL, so they need no shortcut. Type a word such as "dock" in **Find an action**.

| Area | What you can put on a button |
|---|---|
| **Throttle, Flight** | Set speeds, full reverse, stop, approach, fly or warp to what's ahead, warp to a beacon or your structure |
| **Casting, Docking** | Start, commit or back out of a cast, dock, undock, refuel from the dock, empty the dock's hold |
| **Ship** | Ship power, refuel from cargo, scan ahead, swap worn lenses, transponder mode |
| **Cargo** | Stack everything, loot or take the nearest thing |
| **Combat, Mining** | Lock the nearest ship or what's ahead, switch or unlock targets, mine what's ahead, stop all beams |
| **Industry** | Collect, pause or resume jobs. It never collects Coolant |
| **Fleet** | Start, join or leave, regroup, tag or broadcast your target, warp the fleet |
| **Module power** | Power any module on or off by name. All modules with that name switch together |
| **My group** | Power your own set of modules on or off. Make them in **Manage > Module groups** |

- **"Ahead"** means the closest thing to where your ship's nose points, within 15 degrees. It isn't where the camera looks.
- **(hold)** means holding the button for a second, so a bump can't do it. For power, a press turns it on and a hold turns
  it off.
- **There are two of each ship power button,** so you choose what happens to a running Displacement Shield:
  - **Ship power off, keep shield up** switches off the other modules one by one, like the game's own button. It
    takes several seconds. **Ship power off, shield too** cuts everything at once.
  - **Ship power on, keep shield as is** brings back what went off. **Ship power on, lower shield** does what the game's
    own button does.
  - **Ship power on/off** on one button keeps the shield up both ways.
- **Combat, mining, industry and fleet need more access.** Click **Allow extras**, then **Allow** in the game.
- **Each one takes a moment.** The game answers in about a third of a second, and some actions ask it a few things first.
- **Left out on purpose:** anything that destroys, jettisons or sells items, or spends from your wallet.

## Mappings

**Manage** makes, renames and deletes mappings. Good ones to start from:

| Mapping | Idea |
|---|---|
| **Right flies, left looks** | The game steers with the right stick, and the left one looks around |
| **Left hand flies** | All movement on the left stick |
| **Main** | Strafe on the left stick and thumbstick, turn with the twist |

Set a button to **Swap: to the next mapping** to change while you fly. It works in every mapping, so you can always swap
back.

**Share** copies a mapping as a code or saves it as a file. To use someone else's, copy their code and choose **Add from
a copied code**. The mapper stops when you add one, so you can look it over first.

## Have different sticks? Ask your AI agent

This app is built for the Sol-R, but it's one Python file that a coding agent can adapt. Point yours at this repo and
ask something like:

> Read this repo, then make me a version for my [your sticks] in EVE Frontier. Find my sticks' USB ids, buttons and axes
> on this PC first, and ask me to press things when you need to check which is which.

What it will need to change in `solr_mapper.pyw`:

| Part | What it is |
|---|---|
| `VID`, `PIDS`, `NAMES` | The USB ids and names of the two sticks |
| `NBUTTONS`, `AXES`, `AXIS_INDEX` | How many buttons there are, and which axes |
| `AXIS_NAMES`, `LEVERS`, `UPRIGHT`, `PAIRS` | Plain names for each axis, and how each one moves |
| `SPOTS` and `Picture.draw` | Which button is where, and the drawing |

Everything else, such as mappings, sharing and the game link, works the same for any stick.

## Safety

- It changes no game files, and lets go of every key when you stop or switch window.
- It asks GHOST PROTOCOL for observe, navigation, ship, cargo, interface, combat, industry and fleet access. It never asks
  for your wallet.

## Files

| File | What it is |
|---|---|
| `solr_mapper.pyw` | The app |
| `mappings/` | The mappings, one file each |
| `settings.json` | Your PC's own settings, made on first use and kept out of Git |
| `frontier_keys.json` | The game's shortcuts, updated by **Refresh from game** |
| `tests/` | Checks with pretend sticks. They press no keys and don't contact the game: `python tests/test_mapper.py` |

## License

[MIT](LICENSE). Use it, change it and share your own version.

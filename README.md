# Sol-R Mapper

Maps two Thrustmaster Sol-R sticks (left and right) to EVE Frontier controls. EVE Frontier has no built-in
profile for the left Sol-R stick, so without this its axes and buttons do nothing in the game.

## Start it

Double-click `SolR-Mapper.bat`. It needs Windows and Python 3 with tkinter, and nothing else to install.

1. With the mapper stopped, move or press something on a stick to select it.
2. Pick what it should do from the list, or click **Use a key I press**.
3. Click **Start**, then click into the game. Keys are only sent while EVE Frontier is the window in front.

## What a control can do

- **Press a game shortcut** or any key, for as long as it's held.
- **Two actions, one each way**, for an axis: for example strafe left and strafe right.
- **Smooth throttle**, for a lever.
- **Direct actions** that need no key: throttle presets, ship modules on/off by name, fleet calls and more.

The throttle and direct actions go through the game's own external-programs link, GHOST PROTOCOL. Click
**Connect to game** in the mapper, then **Allow** in the game. You can revoke it in the game's settings. The
mapper never asks for wallet or combat permission.

## Files

| File | What it is |
|---|---|
| `solr_mapper.pyw` | The app |
| `my_mapping.json` | Your mapping, saved by the app each time you change it |
| `frontier_keys.json` | The game's shortcuts, updated by **Refresh from game** |
| `tests/test_mapper.py` | Checks the mapping logic without pressing keys or contacting the game |

The game's path is set near the top of `solr_mapper.pyw` (`GHOST`).

# Sol-R Mapper

Maps two Thrustmaster Sol-R sticks (left and right) to EVE Frontier controls. EVE Frontier has no built-in
profile for the left Sol-R stick, so without this its axes and buttons do nothing in the game.

## Start it

Double-click `SolR-Mapper.bat`. It needs Windows and Python 3 with tkinter, and nothing else to install.

1. With the mapper stopped, move or press something on a stick, or click it on the picture.
2. Pick what it should do from the list, or click **Use a key I press**.
3. Click **Start**, then click into the game. Keys are only sent while EVE Frontier is the window in front.

## The picture

Bright orange is what you're pressing now, dark orange is what's set up, and white outlines what you're editing. The
numbers match the ones printed on the Sol-R. Some parts, such as the trigger, have no printed number. Choose
**Manage > Teach the picture my buttons** and press each one when it asks. **Back** undoes the last one, and **Esc** stops and
keeps what you've done. **Manage > Reset the picture** forgets it all without touching your mappings. If a part lights up wrongly, select it and click **Picture wrong?**.

## What a control can do

- **Press a game shortcut** or any key, for as long as it's held.
- **Two actions, one each way**, for an axis: for example strafe left and strafe right.
- **Look around**, for a stick or thumbstick: moves the view like a mouse. Click into space first, so the game holds
  the mouse. In a menu it moves the pointer instead.
- **Smooth throttle**, for a lever.
- **Direct actions** that need no key: throttle presets, ship modules on/off by name, fleet calls and more.
- **Swap mappings** from a stick button, without stopping.

The throttle and direct actions go through the game's own external-programs link, GHOST PROTOCOL. Click
**Connect to game** in the mapper, then **Allow** in the game. You can revoke it in the game's settings. The
mapper never asks for wallet or combat permission.

## Several mappings

Pick the mapping to use at the top of the window. **Manage** makes, renames and deletes them.

Set a stick button to **Swap: to the next mapping**, or to one mapping by name, to change while you fly. That
button works in every mapping, so you can always swap back. You hear a sound when it changes, anything held is let
go, and the throttle waits until you move the lever.

**Share** copies a mapping as a short code to paste in a chat, or saves it as a file. To add someone else's, copy
their code and choose **Add from a copied code**, or open their file. The mapper stops when you add one, so you can
look it over first. Game shortcuts follow each player's own keys.

## Which stick steers

EVE Frontier always steers with the right Sol-R stick by itself, and its **Stick layout: Swapped** setting doesn't
change that. The mapping **Right flies, left looks** works with it. To steer with the left stick instead, turn off
**Enable Gamepad** in the game and map everything on the right stick here.

## Files

| File | What it is |
|---|---|
| `solr_mapper.pyw` | The app |
| `mappings/` | Your mappings, one file each, saved each time you change them |
| `settings.json` | This PC's settings, such as swap buttons (not in Git) |
| `frontier_keys.json` | The game's shortcuts, updated by **Refresh from game** |
| `tests/` | Checks that run without pressing keys or contacting the game |

The game's path is set near the top of `solr_mapper.pyw` (`GHOST`).

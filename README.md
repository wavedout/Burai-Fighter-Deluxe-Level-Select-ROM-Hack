# Burai Fighter Deluxe: Level Select

Adds a configurable level select to **Burai Fighter Deluxe** on Game Boy, with options for lives and weapons.

[Download v1.1 — IPS/BPS patches and instructions](https://github.com/wavedout/Burai-Fighter-Deluxe-Level-Select-ROM-Hack/releases/download/v1.1/Burai-Fighter-Deluxe-Level-Select-v1.1.zip)

## Features

- Start at any of the five stages.
- Choose Eagle, Albatross, Ace or Ultimate difficulty.
- Choose 3, 5, 9, 99 total lives, or Infinite.
- Start with the basic gun, or Laser, Ring or Missile at Level 1, 2 or 3.
- Choose ALL MAX for all three weapons at maximum power, with one equipped.
- Your selected weapon setup returns after death and Continue.
- Continue restores your selected life count.

The title menu keeps NEW GAME, PASSWORD and VS alongside LEVEL SELECT. Normal New Game and password starts keep their original lives and weapon rules. VS remains the original Game Link Cable mode.

## How to play

Choose LEVEL SELECT. Up/Down selects STAGE, LIVES or WEAPONS; Right or A advances the value; Left goes back. Start opens the original difficulty screen, called SELECT LEVEL in the game. B returns to the previous screen. Returning from difficulty preserves your settings.

Lives are total lives, including the player on screen. The HUD shows spare lives: choosing 3 starts with 2 displayed; choosing 99 starts with 98. Infinite displays 99 and does not decrease. Continue restores the selected allowance and keeps your current stage and difficulty.

Laser, Ring and Missile each have three levels, corresponding to one, five and ten pickups. The HUD shows A at maximum power. ALL MAX supplies all three weapons at maximum; EQUIPPED identifies the active gun. You fire one weapon at a time. Collecting another weapon switches to it while keeping the other weapons' stored progress.

After death and Continue, an individual preset restores the originally chosen gun and level. Other weapons keep the original loss/retention rules. Any upgrades earned for the selected gun return to its chosen starting level. ALL MAX restores all three weapons to maximum and equips the originally selected gun. These presets do not restore pods or cobalt bombs. BASE keeps the original equipment-loss rules.

## Apply the patch

Apply **one** included patch to an unmodified **Burai Fighter Deluxe (USA, Europe)** ROM. BPS checks the source ROM and is recommended; IPS is also included. Do not apply both patches or patch an older hack. The download contains patches and instructions, not the game.

| ROM | Size | CRC32 | SHA-256 |
| --- | ---: | --- | --- |
| Original | 65,536 bytes | `3C86F5DB` | `704c24466e0f92e280073af3191dae54b842a8736281c697f8c9d1f35f91b065` |
| v1.1 | 131,072 bytes | `A80BFAA4` | `47c7a03ecfe55e49429072711d6b70fa3a3fd7895f60ebc7eac56af98a424ca3` |

Start fresh after updating. Save states from earlier hack versions are unsupported. Original passwords remain supported; HGDM grants finite lives again.

## Screenshots

| Title menu | Level Select settings | Difficulty | Gameplay |
| --- | --- | --- | --- |
| ![Title menu with Level Select](screenshots/01-title-menu.png) | ![99 lives and Ring Level 1](screenshots/02-level-select.png) | ![Original difficulty selection](screenshots/03-difficulty.png) | ![Gameplay and HUD](screenshots/04-gameplay.png) |

## Source

Build with Python 3:

```sh
python3 source/build_burai.py "/path/to/Burai Fighter Deluxe (USA, Europe).gb"
```

The public v1.1 release uses the exact tested v1.0.7 build; the builder retains that internal output filename.

The builder checks the source CRC32 and writes the ROM and both patches to a local `build/` directory. No ROM is included in the repository or release archive.

## v1.1

Adds weapon levels, ALL MAX and finite 99 lives. Selected weapons return after death and Continue; Continue restores the selected life count. Includes fixes for pause/boss crashes, scrolling-map corruption, GBC/GBA collision reads and the HGDM lives bug.

Verified with complete Eagle campaigns through both New Game and Level Select, including deaths, Game Over and Continue, plus menu, weapon, HUD and VS setup/pause checks. Physical hardware and a live link-cable match were not retested.

Created by **wavedout**. Initial release: September 25, 2026.

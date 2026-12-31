# arefloweredmtn's F-Zero GX mods

## 30 Racers VS

VS Battle with CPU rivals has 4 machines. With this mod it has 30, as in a Grand Prix. That goes for two and three players; with four, the game offers no CPU rivals. You can also make the rivals harder, up to Gachinko, a class above Master that the game never offers.

Nothing of the game is in this repository. You need your own disc image.

### For [FZGX-Native](https://github.com/karamzov123/FZGX-Native)

1. Copy the folder `fzgx-native/30 Racers VS` into the game's `mods` folder.
2. Import your disc again.

To change the class of the rivals, edit `rules.txt` in that folder. Mods with rules need a version of FZGX-Native newer than v0.2.5.

### For GameCube, Wii and Dolphin

This makes a changed copy of your disc image. It needs Python 3 and the USA version (GFZE01) as a plain `.iso`; Dolphin converts other formats.

```
python3 console/patch_iso.py YOUR.iso NEW.iso
python3 console/patch_iso.py YOUR.iso NEW.iso --rivals gachinko --all-machines
```

- `--rivals` sets the class: `novice`, `standard`, `expert`, `master` or `gachinko`.
- `--all-machines` lets you pick every machine, whatever your save has unlocked. FZGX-Native has a setting for that.

VS Battle then gives points on the Grand Prix scale. The total ranking lists the players, as in the original.

Tested in Dolphin with two and three players and 30 machines: race, results, total ranking and Retry. Not tested on a real console.

### What the patch changes

The [decompilation](https://github.com/karamzov123/fzero-gx-decomp) shows where the game decides these things, so a few instructions are enough:

| Function | Change |
| --- | --- |
| `sel_setup_race` | 30 machines instead of 4 |
| `sel_config_main` | the class of the rivals |
| `enemy_ctrl_init` | accepts Gachinko, which it otherwise takes for Standard |
| the setup of a race in `game.c` | divides the memory as in a Grand Prix, or the machines do not fit |
| `game_award_vs_points` | keeps to the four totals there are, where it would write past them |
| `game_progress_is_car_owned` | every machine is owned (`--all-machines`) |

This replaces the patches in the older repository `fzero-gx-online`. Those put 30 machines in every mode, and their Gachinko setting had no effect.

## License

CC0 1.0. `avlz.py` and `linecrypt.py` come from the decompilation.

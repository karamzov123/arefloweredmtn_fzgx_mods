#!/usr/bin/env python3
"""patch_iso.py YOUR.iso NEW.iso [--rivals CLASS] [--all-machines]

Makes a copy of your own F-Zero GX disc image (USA, GFZE01) in which VS Battle with CPU rivals has 30 machines.
Nothing of the game comes with this program: it changes a few instructions in your copy.

  --rivals CLASS    how good the rivals are: novice, standard (as the game has it), expert, master, gachinko
  --all-machines    every machine can be chosen, whatever the save says
"""
import argparse, pathlib, shutil, struct, sys

import avlz
import linecrypt

CLASSES = ['novice', 'standard', 'expert', 'master', 'gachinko']
SEL, MAIN = 'fze.sel.rel', 'enemy_line/line__.bin'

# The places are offsets in the .text section of the module; the names are those of the decompilation.
# sel_setup_race: `car_count_or_course = 4`, for VS Battle with CPU rivals on
MACHINES = (0xEFC, '3AE00004', '3AE0001E')
# sel_config_main: `race_select.class_id = CLASS_STANDARD`, when the players leave the settings of VS Battle
RIVALS = (0x6920, '38000001')
# enemy_ctrl_init: `race_select.class_id > CLASS_MASTER` becomes `> 4`, or Gachinko is taken for Standard
HIGHEST_CLASS = (0xC3D48, '2C040003', '2C040004')
# The memory of a race: VS Battle keeps 10 MB for the course (game_first_sub_heap_size) and 2.2 MB for the machines
# (game_race_heap_size), too little for 30 of them. A Grand Prix divides the same total into 6.2 and 6.0 MB; so does this.
COURSE_MEMORY = (0x36578, '3C0000A0', '3C000063')
MACHINE_MEMORY = (0x36628, '3C600023', '3C600060')
# game_progress_is_car_owned: `return FALSE` becomes `return TRUE`
ALL_MACHINES = (0xF7C34, '38600000', '38600001')
# game_award_vs_points, inlined in game_race_result_init. The game keeps VS totals for four machines and has points for four places,
# but walks through all machines of the race: with 30 it writes over what lies behind. This version leaves out the machines from the
# fifth on, which are always CPU rivals, and takes the points of a Grand Prix (game_race_points_by_place, 0xA4 before the other table).
POINTS = (0x3B648, '''
    8909000E 2C040000 A00A0000 5503103A 38A31480 1CC800A0 7C67282E 7C030214 38C600D4 7C07292E 7CC73214
    40820018 5503083C 38A31478 7C672A2E 38030001 7C072B2E A00A0000 39290001 394A0002 38840001 98060009''', '''
    8909000E    lbz    r8, 14(r9)       slot = race.rank_order[k]
    28080003    cmplwi r8, 3
    41810044    bgt    next
    880AFF5C    lbz    r0, -0xA4(r10)   points = game_race_points_by_place[k]
    5503103A    slwi   r3, r8, 2
    7C633A14    add    r3, r3, r7
    80A31480    lwz    r5, 0x1480(r3)   race.vs_points[slot] += points
    7CA50214    add    r5, r5, r0
    90A31480    stw    r5, 0x1480(r3)
    1CC800A0    mulli  r6, r8, 160
    7CC63A14    add    r6, r6, r7
    980600DD    stb    r0, 0xDD(r6)     race.players[slot].race_points[0] = points
    2C040000    cmpwi  r4, 0
    40820018    bne    next
    5503083C    slwi   r3, r8, 1
    7C633A14    add    r3, r3, r7
    A0A31478    lhz    r5, 0x1478(r3)   race.vs_win_counts[slot]++, for the winner
    38A50001    addi   r5, r5, 1
    B0A31478    sth    r5, 0x1478(r3)
    39290001    next: addi r9, r9, 1
    394A0001    addi   r10, r10, 1
    38840001    addi   r4, r4, 1''')


def words(text):
    """The first word of each line, or every word of a line that holds nothing else"""
    out = []
    for line in text.strip().splitlines():
        parts = line.split()
        out += parts if all(len(p) == 8 for p in parts) else parts[:1]
    return bytes.fromhex(''.join(out))


def text_section(module):
    table = struct.unpack_from('>I', module, 16)[0]
    return struct.unpack_from('>I', module, table + 8)[0] & ~1


def change(module, patch):
    at, old, new = text_section(module) + patch[0], words(patch[1]), words(patch[2])
    if len(old) != len(new) or module[at:at + len(old)] != old:
        sys.exit(f'The game is not as expected at .text+{patch[0]:#x}: this is another version, or already changed.')
    module[at:at + len(new)] = new


def disc_files(image):
    """{path: (offset, size)} of the image"""
    image.seek(0x424)
    at, size = struct.unpack('>II', image.read(8))
    image.seek(at)
    fst = image.read(size)
    count = struct.unpack_from('>I', fst, 8)[0]
    names, files, folders = 12 * count, {}, [('', count)]
    for i in range(1, count):
        while i >= folders[-1][1]:
            folders.pop()
        kind, offset, length = struct.unpack_from('>III', fst, 12 * i)
        start = names + (kind & 0xFFFFFF)
        name = folders[-1][0] + fst[start:fst.index(0, start)].decode('shift-jis')
        if kind >> 24:
            folders.append((name + '/', length))
        else:
            files[name] = offset, length
    return files


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('iso', type=pathlib.Path)
    p.add_argument('new', type=pathlib.Path)
    p.add_argument('--rivals', choices=CLASSES, default='standard')
    p.add_argument('--all-machines', action='store_true')
    a = p.parse_args()
    with a.iso.open('rb') as image:
        if image.read(6) != b'GFZE01':
            sys.exit('This is no plain image (.iso, .gcm) of the USA version, GFZE01. Dolphin converts .rvz and .ciso to .iso.')
        files = disc_files(image)

        def read(name):
            image.seek(files[name][0])
            return image.read(files[name][1])
        sel, line = bytearray(read(SEL)), read(MAIN)
    level = CLASSES.index(a.rivals)
    change(sel, MACHINES)
    change(sel, (*RIVALS, f'3800{level:04X}'))
    module = bytearray(avlz.decompress(linecrypt.crypt(line, 'INT')))
    for patch in COURSE_MEMORY, MACHINE_MEMORY, POINTS:
        change(module, patch)
    if level > 3:
        change(module, HIGHEST_CLASS)
    if a.all_machines:
        change(module, ALL_MACHINES)
    print('Packing the main program, which takes some seconds...')
    packed = linecrypt.crypt(avlz.compress(bytes(module)), 'INT')
    if avlz.decompress(linecrypt.crypt(packed, 'INT')) != module or len(packed) > len(line):
        sys.exit('The changed program does not fit in its place on the disc.')
    if a.new.exists() and a.new.samefile(a.iso):
        sys.exit('Give the new image another name.')
    shutil.copyfile(a.iso, a.new)
    with a.new.open('r+b') as image:
        image.seek(files[SEL][0])
        image.write(sel)
        image.seek(files[MAIN][0])
        image.write(packed.ljust(len(line), b'\0'))
    print(f'{a.new}: 30 machines in VS Battle, rivals {a.rivals}' + (', all machines' if a.all_machines else ''))


if __name__ == '__main__':
    main()

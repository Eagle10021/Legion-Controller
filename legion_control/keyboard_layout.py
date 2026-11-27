"""Geometry of the keyboard drawing, shared by both window designs."""


def _legion5_gen6_keys():
    """
    Key rectangles (x1, y1, x2, y2) of the Legion 5 Gen 6 (15ACH6H) keyboard, measured from a photo of the part,
    in a 1400 x 535 layout space. Returns (keys, body_outline_polygon).
    """
    keys = []

    def run(x, y1, y2, n, pitch=79.5, w=72):
        for i in range(n):
            keys.append((x + i * pitch, y1, x + i * pitch + w, y2))

    def numpad(y1, y2, n=3):
        for i in range(n):
            keys.append((1145 + i * 65, y1, 1200 + i * 65, y2))

    fw = (1380 - 19 * 8) / 20  # function row: 20 equal keys, Esc to PgDn
    for i in range(20):
        keys.append((10 + i * (fw + 8), 22, 10 + i * (fw + 8) + fw, 62))
    keys.append((10, 85, 65, 145))                      # `
    run(72, 85, 145, 12)                                # 1 ... =
    keys.append((1025, 85, 1135, 145))                  # Backspace
    numpad(85, 145, 4)                                  # NumLock / * -
    keys.append((10, 155, 105, 215))                    # Tab
    run(112, 155, 215, 13)                              # Q ... backslash
    numpad(155, 215)                                    # 7 8 9
    keys.append((1340, 155, 1390, 290))                 # numpad + (two rows tall)
    keys.append((10, 230, 130, 295))                    # CapsLk
    run(137, 230, 295, 11)                              # A ... '
    keys.append((1010, 230, 1135, 295))                 # Enter
    numpad(230, 295)                                    # 4 5 6
    keys.append((10, 305, 175, 370))                    # Shift
    run(182, 305, 370, 10)                              # Z ... /
    keys.append((976, 305, 1135, 370))                  # Shift
    numpad(305, 370)                                    # 1 2 3
    keys.append((1340, 305, 1390, 440))                 # numpad Enter (two rows tall)
    for x1, x2 in ((10, 95), (102, 172), (180, 258), (265, 337), (345, 725), (733, 800), (808, 880)):
        keys.append((x1, 390, x2, 455))                 # Ctrl Fn Win Alt Space Alt Ctrl
    keys.append((976, 380, 1046, 440))                  # Up
    keys.append((1145, 380, 1265, 440))                 # numpad 0 (double wide)
    keys.append((1275, 380, 1330, 440))                 # numpad .
    for x1, x2 in ((890, 965), (976, 1046), (1056, 1135)):
        keys.append((x1, 448, x2, 515))                 # Left Down Right (below the bottom row)
    body = [(0, 10), (1400, 10), (1400, 462), (1142, 462), (1142, 525), (882, 525), (882, 462), (0, 462)]
    return keys, body


KEYS, BODY = _legion5_gen6_keys()
LAYOUT_W, LAYOUT_H = 1400, 535
# Zones by key centre: the main block in thirds, then the numpad (with Home/End/PgUp/PgDn above it)
_ZONE_SPLITS = (380, 760, 1140)
ZONE_BANDS = ((10, 380), (380, 760), (760, 1140), (1140, 1390))


def _zone_of(x):
    return next((i for i, edge in enumerate(_ZONE_SPLITS) if x < edge), 3)


KEY_ZONES = [_zone_of((k[0] + k[2]) / 2) for k in KEYS]

"""Generate four- and five-string practice TAB from monophonic MIDI numbers."""
import argparse

# High string first, matching the displayed TAB rows.
TUNINGS = {4: (43, 38, 33, 28), 5: (43, 38, 33, 28, 23)}


def fingering(notes, strings, frets=21):
    """Minimize fret travel and string changes within each playable phrase."""
    result = []
    layers = []

    def finish_phrase():
        if layers:
            pos = min(layers[-1], key=layers[-1].get)
            path = []
            for layer in reversed(layers):
                path.append(pos)
                pos = layer[pos][1]
            result.extend(reversed(path))
            layers.clear()

    for pitch in notes:
        layer = {}
        for row, base in enumerate(TUNINGS[strings]):
            fret = pitch - base
            if not 0 <= fret <= frets:
                continue
            cost, prev = (0, None)
            if layers:
                cost, prev = min(
                    (score + 3 * abs(fret - f) + 2 * abs(row - r), (r, f))
                    for (r, f), (score, _) in layers[-1].items()
                )
            layer[row, fret] = (cost + fret, prev)
        if layer:
            layers.append(layer)
        else:
            finish_phrase()
            result.append(None)
    finish_phrase()
    return result


def tab(notes, strings):
    positions = fingering(notes, strings)
    lines = []
    for row, name in enumerate("GDAEB"[:strings]):
        cells = [str(p[1]) if p and p[0] == row else "" for p in positions]
        lines.append(name + "|" + "".join(c.center(4, "-") for c in cells) + "|")
    for i, (pitch, pos) in enumerate(zip(notes, positions), 1):
        if pos is None:
            lines.append(f"! 第 {i} 音 MIDI {pitch} 超出音域，保留空格")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notes", nargs="+", type=int, help="MIDI notes, 0–127")
    args = parser.parse_args()
    if any(n < 0 or n > 127 for n in args.notes):
        parser.error("MIDI 音符范围为 0–127")
    for count in TUNINGS:
        print(f"{count} 弦 TAB")
        print(tab(args.notes, count))

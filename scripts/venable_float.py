"""Is the ice at the edge of Venable Ice Shelf still resting on the ground?

Radar flights measured how deep the ground lies under the ice. Ice resting on ground that
deep must stand at least so high above the sea; any lower and it has to float. This script
recomputes that floating level from the measured ground and compares it with dated surfaces.
It starts from saved profile values, not from the raw radar files. Needs matplotlib.

python3 scripts/venable_float.py
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "docs/data/venable-section.json"
SHOWN = {"Nov 2014": "#123f78", "Dec 2021": "#1baf7a", "Oct 2024": "#d64545"}


def floating_level(bed, constants):
    """Lowest surface height, in metres, at which ice can still rest on ground at height bed.

    C ties the sum to ice that is known to float: on the shelf next door, surface height
    equals C plus (1 - ice/water density) times radar thickness.
    """
    air = constants["firn_air_m"]  # metres of air in the snow on top
    ice, water = constants["rho_i"], constants["rho_w"]
    sea = constants["C"] - 0.939 * air
    return sea + air + (water / ice - 1) * (sea - bed)


def draw(data, across, level):
    ink, soft = "#0b0b0b", "#52514e"
    plt.rcParams.update({"font.size": 11, "axes.edgecolor": "#c3c2b7", "text.color": ink,
                         "axes.labelcolor": soft, "xtick.color": soft, "ytick.color": soft})
    for name, size in (("venable-float", (11, 7.6)), ("venable-float-mobile", (5.2, 8.6))):
        figure, (top, bottom) = plt.subplots(2, 1, figsize=size, sharex=True, height_ratios=[1.5, 1])
        error = data["floating_level_sigma_m"]
        top.fill_between(across, [v - error for v in level], [v + error for v in level], color="#d9d8d2", lw=0)
        top.plot(across, level, color="#52514e", lw=2, ls="--", label="Floating level (grey: uncertainty)")
        for when, colour in SHOWN.items():
            top.plot(across, data["surfaces_m"][when], color=colour, lw=2, label=f"Ice surface, {when}")
        top.set_title("Ice surface and the level where it must float", loc="left", fontsize=12)
        top.set_ylabel("height, metres")
        top.set_ylim(25, 215)
        top.legend(frameon=False, loc="upper left", fontsize=10, ncols=2 if size[0] > 8 else 1)
        top.grid(axis="y", color="#e6e5df", lw=0.8)
        bottom.fill_between(across, data["bed_m"], data["surfaces_m"]["Nov 2014"], color="#cde2fb", lw=0)
        bottom.fill_between(across, -1200, data["bed_m"], color="#8f7a66", lw=0)
        bottom.text(across[len(across) // 2], -480, "ice", ha="center")
        bottom.text(across[len(across) // 2], -1150, "ground", ha="center", color="white")
        bottom.set_title("The ground measured by radar in 2011", loc="left", fontsize=12)
        bottom.set(ylabel="height, metres", xlabel="distance across the glacier, km", ylim=(-1200, 220))
        for axis in (top, bottom):
            axis.spines[["top", "right"]].set_visible(False)
        figure.tight_layout()
        figure.savefig(ROOT / f"docs/assets/{name}.png", dpi=120, metadata={"Software": None})


def main():
    data = json.loads(DATA.read_text())
    level = [floating_level(bed, data["constants"]) for bed in data["bed_m"]]
    assert max(abs(a - b) for a, b in zip(level, data["floating_level_m"])) < 0.5
    across = [round(v - data["y_km"][0], 2) for v in data["y_km"]]
    trough = [i for i, y in enumerate(data["y_km"]) if 69 <= y <= 72.5]
    for when, surface in data["surfaces_m"].items():
        gaps = [surface[i] - level[i] for i in trough if surface[i] == surface[i] and surface[i] is not None]
        print(f"{when}: lowest point {min(gaps):+.0f} m from the floating level")
    draw(data, across, level)


if __name__ == "__main__":
    main()

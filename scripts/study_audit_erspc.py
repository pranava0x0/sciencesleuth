"""Read the ERSPC Figure 2B vector endpoints and invert the published NNI intervals."""
import argparse
from hashlib import sha256
import json
from math import hypot
from pathlib import Path

import fitz


PDF_SHA256 = "e4c391c4c2e63e63d9cb99a0088cb4a5ff6e9ed1fa9d5708734302a8de418b08"
# Table 2 number needed to invite, in the printed order (estimate, low, high).
NNI = {9: (1919, 903, 14308), 11: (1041, 679, 3486), 13: (803, 538, 1927),
       16: (628, 419, 1481), 23: (456, 306, 943)}


def endpoint_ys(path):
    """Get the y-coordinates on a curve or confidence ribbon's right edge."""
    right = path["rect"].x1
    return sorted({point.y for item in path["items"] for point in item[1:]
                   if isinstance(point, fitz.Point) and abs(point.x - right) < 0.0005})


def reproduce(pdf):
    if sha256(pdf.read_bytes()).hexdigest() != PDF_SHA256:
        raise ValueError("Expected the publisher PDF with the Erasmus repository cover sheet.")
    with fitz.open(pdf) as document:
        paths = document[8].get_drawings()  # Printed p. 1676.
    y_zero = paths[75]["rect"].y0
    y_two = paths[79]["rect"].y0
    points_per_percentage_point = (y_zero - y_two) / 2

    arms = {}
    for name, curve, ribbon in (("screening", 71, 73), ("control", 72, 74)):
        [y_estimate] = endpoint_ys(paths[curve])
        y_upper, y_lower = endpoint_ys(paths[ribbon])
        estimate, lower, upper = [(y_zero - y) / points_per_percentage_point
                                  for y in (y_estimate, y_lower, y_upper)]
        arms[name] = {"risk_percent": estimate, "pointwise_interval_percent": [lower, upper]}

    difference = arms["control"]["risk_percent"] - arms["screening"]["risk_percent"]
    half_widths = [(upper - lower) / 2 for lower, upper in
                   (arm["pointwise_interval_percent"] for arm in arms.values())]
    half_width = hypot(*half_widths)
    return {
        "figure_page": 1676,
        "pdf_sha256": PDF_SHA256,
        "plot_axis_pdf_points": {"0_percent": y_zero, "2_percent": y_two},
        "arms": arms,
        "curve_difference_percentage_points": difference,
        "independent_normal_approximation_percentage_points": [difference - half_width, difference + half_width],
        "reciprocal_percentage_points": {
            year: [100 / estimate, 100 / upper, 100 / lower]
            for year, (estimate, lower, upper) in NNI.items()
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    print(json.dumps(reproduce(parser.parse_args().pdf), indent=2, allow_nan=False))

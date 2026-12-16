from collections import defaultdict
from pathlib import Path
from typing import Iterable

import matplotlib
from tdemocracy.model import NuclearTransientReport

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages


def render_reports(reports: Iterable[NuclearTransientReport], output_path: Path) -> int:
    object_ids = set()

    with PdfPages(output_path) as pdf:
        for report in reports:
            object_ids.add(report.object.id)
            by_band = defaultdict(list)
            for point in report.photometry:
                by_band[point.band].append(point)

            figure, axis = plt.subplots()
            for band, points in by_band.items():
                axis.errorbar(
                    [point.time for point in points],
                    [point.flux for point in points],
                    yerr=[point.fluxerr for point in points],
                    fmt="o",
                    label=band,
                )
            axis.set_title(f"Object {report.object.id}")
            axis.set_xlabel("Time (MJD)")
            axis.set_ylabel("Flux")
            if by_band:
                axis.legend()
            pdf.savefig(figure)
            plt.close(figure)

    return len(object_ids)

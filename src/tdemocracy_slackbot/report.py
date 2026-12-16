from collections.abc import Iterable
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from astropy.table import Table
from matplotlib.backends.backend_pdf import PdfPages
from tdemocracy.model import NuclearTransientReport

BANDCOLORS = {
    "lsstu": {"label": "LSST u", "c": "blue"},
    "lsstg": {"label": "LSST g", "c": "green"},
    "lsstr": {"label": "LSST r", "c": "red"},
    "lssti": {"label": "LSST i", "c": "orange"},
    "lsstz": {"label": "LSST z", "c": "darkred"},
    "lssty": {"label": "LSST y", "c": "brown"},
}


def calc_mag(data: Table, snr: float, fallback_zp):
    # Prefer per-point zp from tabulator output, fallback to function argument
    if "zp" in data.colnames:
        zps = np.asarray(data["zp"], dtype=float)
    else:
        zps = np.full(len(data), float(fallback_zp), dtype=float)

    # -- Transform flux to mags (AB) --
    flux = np.asarray(data["flux"], dtype=float)
    fluxerr = np.asarray(data["fluxerr"], dtype=float)

    mag = np.full_like(flux, np.nan, dtype=float)
    det_mask = flux / fluxerr >= snr
    mag[det_mask] = -2.5 * np.log10(flux[det_mask]) + zps[det_mask]
    data["mag"] = mag

    # Asymmetric magnitude errors from flux±fluxerr
    flux_plus = flux + fluxerr
    flux_minus = flux - fluxerr

    # Guard against non-positive fluxes (log undefined)
    mag_plus = np.full_like(flux, np.nan, dtype=float)
    mag_minus = np.full_like(flux, np.nan, dtype=float)

    ok_plus = flux_plus > 0
    ok_minus = flux_minus > 0

    mag_plus[ok_plus] = -2.5 * np.log10(flux_plus[ok_plus]) + zps[ok_plus]
    mag_minus[ok_minus] = -2.5 * np.log10(flux_minus[ok_minus]) + zps[ok_minus]

    mag = np.asarray(data["mag"], dtype=float)

    data["magerrmin"] = mag - mag_plus
    data["magerrmax"] = mag_minus - mag


def candidate_plot(report: NuclearTransientReport) -> plt.Figure:
    table = Table([p.model_dump() for p in report.photometry])
    calc_mag(table, snr=5, fallback_zp=31.5)

    fig, (info_ax, lc_mag_ax, lc_flux_ax) = plt.subplots(
        nrows=3, sharex=True, gridspec_kw={"height_ratios": [2.2, 3, 3], "hspace": 0.1}
    )

    host = report.host
    assert host is not None

    # info box
    info = [
        f"Object        {report.object.id}",
        "Host ",
        f" catalog      {host.primary_source}",
        f" distance     {host.distance:.4f} arcsec",
        f"Position RMS  {report.mean_position.std:.4f} arcsec",
    ]
    info_ax.axis("off")
    info_ax.text(
        0.0,
        1,
        "\n".join(info),
        va="top",
        ha="left",
        fontsize=8.5,
        alpha=0.9,
        wrap=True,
        fontfamily="monospace",
        transform=info_ax.transAxes,
    )
    info_ax.text(
        0.5,
        1,
        "Lasair",
        va="top",
        ha="left",
        fontsize=8.5,
        alpha=0.9,
        wrap=True,
        url=f"https://lasair.lsst.ac.uk/objects/{report.object.id}/",
        transform=info_ax.transAxes,
        color="royalblue",
        bbox=dict(boxstyle="round", fc="cornflowerblue", ec="royalblue", alpha=0.4),
    )

    for fid in np.unique(table["band"]):
        ftable = table[table["band"] == fid]
        lc_mag_ax.errorbar(
            ftable["time"],
            ftable["mag"],
            yerr=[ftable["magerrmin"], ftable["magerrmax"]],
            color=BANDCOLORS[fid]["c"],
            fmt=".",
            markersize=9,
            label=BANDCOLORS[fid]["label"],
            mew=0.5,
            zorder=2,
        )
        lc_flux_ax.errorbar(
            ftable["time"],
            ftable["flux"],
            yerr=ftable["fluxerr"],
            color=BANDCOLORS[fid]["c"],
            fmt=".",
            markersize=9,
            mew=0.5,
            zorder=2,
        )
    lc_mag_ax.set_ylim(lc_mag_ax.get_ylim()[::-1])
    lc_mag_ax.legend(
        ncols=len(np.unique(table["band"])),
        loc="lower center",
        bbox_to_anchor=(0.5, 1),
        frameon=False,
    )
    lc_flux_ax.set_xlabel("Time [MJD]")
    lc_flux_ax.set_ylabel("Flux [nJy]")
    lc_mag_ax.set_ylabel("Magnitude [mag]")

    return fig


def render_reports(
    reports: Iterable[NuclearTransientReport], output_path: Path, max_n: int
) -> int:
    object_ids = {r.object.id for r in reports}
    reports = sorted(
        reports, key=lambda r: max([p.time for p in r.photometry]), reverse=True
    )

    with PdfPages(output_path) as pdf:
        for obj in list(object_ids)[:max_n]:
            report = None
            for report in reports:
                if report.object.id == obj:
                    break
            if not report:
                raise RuntimeError(f"No report for {obj} not found")
            fig = candidate_plot(report)
            pdf.savefig(fig)
            plt.close(fig)

    return len(object_ids)

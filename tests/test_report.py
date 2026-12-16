from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt

from tdemocracy_slackbot.report import render_reports


@dataclass
class FakePoint:
    time: float
    flux: float
    fluxerr: float
    band: str


@dataclass
class FakeObject:
    id: int


@dataclass
class FakeReport:
    object: FakeObject
    photometry: list[FakePoint]


class FakePdfPages:
    instances = []

    def __init__(self, path: Path):
        self.path = path
        self.saved_figures = []
        self.closed = False
        self.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.closed = True

    def savefig(self, figure):
        self.saved_figures.append(figure)


def test_render_reports_counts_unique_objects_and_saves_one_page_per_report(
    monkeypatch, tmp_path
):
    monkeypatch.setattr("tdemocracy_slackbot.report.PdfPages", FakePdfPages)
    reports = [
        FakeReport(FakeObject(1), [FakePoint(1, 2, 0.1, "g")]),
        FakeReport(FakeObject(1), [FakePoint(2, 3, 0.1, "r")]),
    ]

    assert render_reports(reports, tmp_path / "overview.pdf") == 1
    assert len(FakePdfPages.instances[-1].saved_figures) == 2

    plt.close("all")


def test_render_reports_handles_empty_photometry(monkeypatch, tmp_path):
    monkeypatch.setattr("tdemocracy_slackbot.report.PdfPages", FakePdfPages)

    assert render_reports(
        [FakeReport(FakeObject(1), [])], tmp_path / "overview.pdf"
    ) == 1
    assert len(FakePdfPages.instances[-1].saved_figures) == 1

    plt.close("all")


def test_render_reports_handles_empty_iterator(monkeypatch, tmp_path):
    monkeypatch.setattr("tdemocracy_slackbot.report.PdfPages", FakePdfPages)

    assert render_reports(iter(()), tmp_path / "overview.pdf") == 0
    assert FakePdfPages.instances[-1].saved_figures == []

"""Turn an uploaded file (xlsx, csv, MT5 html report) into a grid of rows.

Merged / colspan cells are expanded into blank cells so headers and data line up,
which is how both the MT5 xlsx and html reports lay out their tables.
"""
from __future__ import annotations

import csv
import io
from html.parser import HTMLParser

Grid = list[list[object]]
SHEET_BREAK = "\x00--sheet--\x00"


class UnsupportedFile(ValueError):
    pass


def _decode(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    if data[:3] == b"\xef\xbb\xbf":
        return data[3:].decode("utf-8")
    # MT5 html reports are UTF-16 LE without BOM sometimes: lots of NUL bytes
    if data[:200].count(b"\x00") > 50:
        return data.decode("utf-16-le", errors="replace")
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def read_xlsx(data: bytes) -> Grid:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    grid: Grid = []
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            grid.append(list(row))
        grid.append([SHEET_BREAK])  # sheet separator
    wb.close()
    return grid


def read_csv(data: bytes) -> Grid:
    text = _decode(data)
    sample = text[:5000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    return [list(r) for r in csv.reader(io.StringIO(text), dialect)]


class _TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: Grid = []
        self._row: list[object] | None = None
        self._cell: list[str] | None = None
        self._span = 1

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
            a = dict(attrs)
            try:
                self._span = max(1, min(50, int(a.get("colspan") or 1)))
            except ValueError:
                self._span = 1
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._row.extend([None] * (self._span - 1))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def read_html(data: bytes) -> Grid:
    p = _TableParser()
    p.feed(_decode(data))
    p.close()
    return p.rows


def read_any(filename: str, data: bytes) -> tuple[str, Grid]:
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xlsm")) or data[:2] == b"PK":
        return "xlsx", read_xlsx(data)
    if name.endswith(".xls"):
        # Old binary .xls is not supported; MT5 "xls" exports are often html in disguise.
        head = _decode(data[:4000]).lower()
        if "<html" in head or "<table" in head:
            return "html", read_html(data)
        raise UnsupportedFile("Old .xls files are not supported. Save it as .xlsx or .csv and upload again.")
    if name.endswith((".htm", ".html")):
        return "html", read_html(data)
    head = _decode(data[:4000]).lower()
    if "<html" in head or "<table" in head:
        return "html", read_html(data)
    if name.endswith((".csv", ".txt", ".tsv")) or True:
        return "csv", read_csv(data)

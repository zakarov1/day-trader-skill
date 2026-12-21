"""Tiny HTML table extractor (standard library html.parser)."""

from html.parser import HTMLParser


class _TP(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []      # list of (attrs, rows); rows = list of list of (text, href)
        self._stack = []      # open tables
        self._row = None
        self._cell = None
        self._href = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self._stack.append((a, []))
        elif not self._stack:
            return
        elif tag == "tr":
            self._row = []
        elif tag in ("td", "th"):
            self._cell = []
            self._href = None
        elif tag == "a" and self._cell is not None and self._href is None:
            self._href = a.get("href")
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag):
        if tag == "table" and self._stack:
            self.tables.append(self._stack.pop())
        elif not self._stack:
            return
        elif tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append((" ".join("".join(self._cell).split()), self._href))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self._stack[-1][1].append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def tables(html):
    """Every table in document order of closing: [(attrs, rows)], rows of [(text, href)]."""
    p = _TP()
    p.feed(html)
    p.close()
    return p.tables


def table_dicts(rows):
    """First row as header -> list of {header: text} (and '_href_<header>' links)."""
    if not rows:
        return []
    head = [t for t, _ in rows[0]]
    out = []
    for r in rows[1:]:
        if len(r) != len(head):
            continue
        d = {}
        for (t, href), h in zip(r, head):
            d[h] = t
            if href:
                d["_href_" + h] = href
        out.append(d)
    return out

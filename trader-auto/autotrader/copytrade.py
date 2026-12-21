"""Copy-trading: public disclosures of what other traders bought, turned into
events and then into strategies the backtester and allocator treat like any
other.

Every source is public and free. Each one is fetched independently; a source
that fails (site down, layout changed, blocked) is logged and skipped, never
fatal. Events carry the DISCLOSURE date (when the public could first see
them), never the trade date, so the backtest has no look-ahead.

Sources
  congress_house   House Clerk Periodic Transaction Reports (PDFs, via trader-pelosi)
  congress_senate  Senate eFD electronic PTRs (efdsearch.senate.gov)
  insiders         SEC Form 4 open-market purchases >= $100k (openinsider.com
                   screener, which mirrors EDGAR; SEC EDGAR direct as fallback)
  funds_13f        SEC 13F-HR holdings of famous funds (Berkshire, Pershing
                   Square, Scion, Appaloosa, Duquesne, ...), consensus portfolio
  activists_13d    SEC Schedule 13D new stakes by activists (Icahn, Elliott,
                   Starboard, Trian, ValueAct, Jana, ...)
  superinvestors   Dataroma's consensus "grand portfolio" of ~80 superinvestors
  ark              ARK Invest's daily published ETF holdings, day-over-day buys
"""

import csv
import datetime as dt
import gzip
import importlib.util
import io
import json
import math
import os
import re
import urllib.parse
import urllib.request
import http.cookiejar
import xml.etree.ElementTree as ET

from . import net
from .htmltable import tables, table_dicts
from .strategies import Strategy

HERE = os.path.dirname(os.path.abspath(__file__))
PTR_PY = os.path.join(HERE, "..", "..", "trader-pelosi", "ptr.py")


def norm_ticker(t):
    t = (t or "").strip().upper().replace(".", "-").replace("/", "-")
    if not re.fullmatch(r"[A-Z][A-Z0-9\-]{0,6}", t):
        return None
    return t


def ev(date, sym, side, actor, source, usd=None, note=""):
    return {"date": date, "sym": sym, "side": side, "actor": actor, "source": source,
            "usd": usd, "note": note}


def _days_ago(n, today=None):
    return ((today or dt.date.today()) - dt.timedelta(days=n)).isoformat()


# ================================================================= House

def _ptr_module():
    spec = importlib.util.spec_from_file_location("trader_ptr", PTR_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def congress_house(cache, since, offline=False, log=print, max_docs=2500):
    ptr = _ptr_module()
    out = []
    y0, y1 = int(since[:4]), dt.date.today().year
    for year in range(y0, y1 + 1):
        rel = "house/%dFD.zip" % year
        try:
            raw = cache.fetch(rel, ptr.INDEX_URL % (year, "FD"),
                              max_age=None if year < y1 else 12 * 3600, offline=offline)
            rows = ptr.parse_index(ptr.read_index_bytes(raw), year)
        except (net.NetError, Exception) as exc:  # noqa: BLE001 - one bad year never stops the rest
            log("house %d index: %s" % (year, exc))
            continue
        rows = [r for r in rows if r["type"] == "P" and (r["filed"] or "") >= since]
        for r in rows[:max_docs]:
            out.extend(_house_doc(ptr, cache, r, offline, log))
    return out


def _house_doc(ptr, cache, r, offline, log):
    rel = "house/ptr/%s.json" % r["doc_id"]
    hit = cache.read(rel)
    if hit is not None:
        rep = json.loads(hit.decode())
    elif offline:
        return []
    else:
        try:
            pdf = net.get(ptr.PTR_URL % (r["year"], r["doc_id"]), timeout=60)
        except net.NetError as exc:
            log("house %s: %s" % (r["doc_id"], exc))
            return []
        rep = {"rows": []}
        if pdf.startswith(b"%PDF"):
            tmp = cache.path("house", "tmp.pdf")
            with open(tmp, "wb") as fh:
                fh.write(pdf)
            text = ptr.pdf_to_text(tmp)
            if text is None:
                log("house: pdftotext missing, skipping House PTRs")
                return []
            try:
                rep = ptr.parse_ptr_text(text, filed=r["filed"])
            except Exception as exc:  # noqa: BLE001
                log("house %s parse: %s" % (r["doc_id"], exc))
        keep = [{k: x.get(k) for k in ("ticker", "type", "date", "amount_low", "asset_type",
                                       "owner")} for x in rep.get("rows", [])]
        cache.write(rel, json.dumps({"rows": keep}).encode())
        rep = {"rows": keep}
    out = []
    for x in rep["rows"]:
        sym = norm_ticker(x.get("ticker"))
        if not sym or x.get("asset_type") not in (None, "ST"):
            continue
        side = {"P": "buy", "S": "sell", "S (partial)": "sell"}.get(x.get("type"))
        if side:
            out.append(ev(r["filed"], sym, side, r["name"], "congress_house",
                          x.get("amount_low"), "traded %s" % x.get("date")))
    return out


# ================================================================= Senate

SENATE = "https://efdsearch.senate.gov"


def _senate_session():
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    home = net.get(SENATE + "/search/home/", opener=op).decode("utf-8", "replace")
    m = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', home)
    if not m:
        raise net.NetError("senate: no csrf token on the agreement page")
    net.get(SENATE + "/search/home/", opener=op,
            data={"prohibition_agreement": "1", "csrfmiddlewaretoken": m.group(1)},
            headers={"Referer": SENATE + "/search/home/"})
    tok = next((c.value for c in jar if c.name == "csrftoken"), m.group(1))
    return op, tok


def parse_senate_ptr(html):
    """Rows from a Senate eFD electronic PTR page."""
    out = []
    for _, rows in tables(html):
        for d in table_dicts(rows):
            if "Ticker" in d and "Type" in d:
                out.append(d)
    return out


def congress_senate(cache, since, offline=False, log=print):
    out = []
    rel_list = "senate/list-%s.json" % dt.date.today().isoformat()
    listing = cache.read(rel_list)
    op = tok = None
    if listing is None and not offline:
        try:
            op, tok = _senate_session()
            rows, start = [], 0
            sd = dt.date.fromisoformat(since).strftime("%m/%d/%Y 00:00:00")
            while True:
                doc = json.loads(net.get(
                    SENATE + "/search/report/data/", opener=op,
                    headers={"Referer": SENATE + "/search/", "X-CSRFToken": tok},
                    data={"start": str(start), "length": "100", "report_types": "[11]",
                          "filer_types": "[]", "submitted_start_date": sd,
                          "submitted_end_date": "", "candidate_state": "",
                          "senator_state": "", "office_id": "", "first_name": "",
                          "last_name": "", "csrfmiddlewaretoken": tok}).decode())
                rows += doc.get("data", [])
                start += 100
                if start >= int(doc.get("recordsFiltered", 0)) or start > 5000:
                    break
            listing = json.dumps(rows).encode()
            cache.write(rel_list, listing)
        except (net.NetError, ValueError) as exc:
            log("senate listing: %s" % exc)
            return out
    if listing is None:
        return out
    fails = 0
    for row in json.loads(listing.decode()):
        # [first, last, office, link html, filed mm/dd/yyyy]
        try:
            first, last, link, filed = row[0], row[1], row[3], row[4]
        except (IndexError, TypeError):
            continue
        m = re.search(r'href="(/search/view/ptr/[^"]+)"', link)
        if not m:
            continue  # paper filing (scanned): not machine-readable
        filed_iso = dt.datetime.strptime(filed.strip()[:10], "%m/%d/%Y").date().isoformat()
        rel = "senate/ptr/%s.json" % m.group(1).rstrip("/").split("/")[-1]
        hit = cache.read(rel)
        if hit is None:
            if offline:
                continue
            try:
                if op is None:
                    op, tok = _senate_session()
                html = net.get(SENATE + m.group(1), opener=op,
                               headers={"Referer": SENATE + "/search/"}).decode("utf-8", "replace")
                hit = json.dumps(parse_senate_ptr(html)).encode()
                cache.write(rel, hit)
                fails = 0
            except net.NetError as exc:
                fails += 1
                if fails <= 3:
                    log("senate %s: %s" % (m.group(1), exc))
                if fails >= 10:
                    log("senate: 10 report pages refused in a row; using the listing only")
                    break
                continue
        who = ("%s %s" % (first, last)).strip()
        for d in json.loads(hit.decode()):
            sym = norm_ticker(d.get("Ticker"))
            kind = (d.get("Type") or "").lower()
            if not sym or "stock" not in (d.get("Asset Type") or "stock").lower():
                continue
            side = "buy" if "purchase" in kind else "sell" if "sale" in kind else None
            if side:
                low = re.findall(r"\$([\d,]+)", d.get("Amount") or "")
                out.append(ev(filed_iso, sym, side, who, "congress_senate",
                              int(low[0].replace(",", "")) if low else None,
                              "traded %s" % d.get("Transaction Date")))
    return out


# ================================================================= insiders

OPENINSIDER = ("http://openinsider.com/screener?s=&o=&pl=&ph=&ll=&lh=&fd=%d&fdr=&td=0&tdr="
               "&fdlyl=&fdlyh=&daysago=&xp=1&vl=100&vh=&ocl=&och=&sic1=-1&sicl=100&sich=9999"
               "&grp=0&nfl=&nfh=&nil=&nih=&nol=&noh=&v2l=&v2h=&oc2l=&oc2h=&sortcol=0"
               "&cnt=1000&page=%d")


def parse_openinsider(html):
    out = []
    for attrs, rows in tables(html):
        if "tinytable" not in (attrs.get("class") or ""):
            continue
        for d in table_dicts(rows):
            filed = (d.get("Filing Date") or d.get("Filing\xa0Date") or "")[:10]
            sym = norm_ticker(d.get("Ticker"))
            ttype = d.get("Trade Type") or d.get("Trade\xa0Type") or ""
            val = re.sub(r"[^\d]", "", d.get("Value") or "")
            if not (sym and re.fullmatch(r"\d{4}-\d{2}-\d{2}", filed) and ttype.startswith("P")):
                continue
            out.append(ev(filed, sym, "buy", "%s (%s)" % (d.get("Insider Name", "?"),
                                                         d.get("Title", "")),
                          "insiders", int(val) if val else None,
                          "traded %s" % (d.get("Trade Date") or "")))
    return out


def insiders(cache, since, offline=False, log=print):
    days = max(30, (dt.date.today() - dt.date.fromisoformat(since)).days)
    out = []
    for page in range(1, 11):
        rel = "insiders/oi-%s-%d.html.gz" % (dt.date.today().isoformat(), page)
        try:
            raw = cache.read(rel)
            if raw is None:
                if offline:
                    break
                raw = gzip.compress(net.get(OPENINSIDER % (days, page), timeout=60))
                cache.write(rel, raw)
            got = parse_openinsider(gzip.decompress(raw).decode("utf-8", "replace"))
        except net.NetError as exc:
            log("insiders page %d: %s" % (page, exc))
            break
        out += got
        if len(got) < 900:
            break
    if not out and not offline:
        out = insiders_edgar(cache, log=log)
    return out


def insiders_edgar(cache, log=print, syms=None, per_company=40):
    """Fallback: Form 4 purchases straight from EDGAR for a watchlist."""
    from .data import STOCKS
    tick = sec_tickers(cache)
    out = []
    for sym in syms or STOCKS:
        cik = tick.get(sym.replace("-", "."), tick.get(sym, {})).get("cik")
        if not cik:
            continue
        try:
            sub = sec_submissions(cache, cik)
        except net.NetError as exc:
            log("form4 %s: %s" % (sym, exc))
            continue
        for f in _recent(sub, ("4",))[:per_company]:
            doc = f["primaryDocument"].split("/")[-1]
            acc = f["accessionNumber"].replace("-", "")
            rel = "sec/f4/%s.xml" % acc
            try:
                raw = cache.fetch(rel, "https://www.sec.gov/Archives/edgar/data/%d/%s/%s"
                                  % (cik, acc, doc))
            except net.NetError:
                continue
            usd, who = parse_form4(raw)
            if usd >= 100000:
                out.append(ev(f["filingDate"], sym, "buy", who, "insiders", usd, "Form 4"))
    return out


def parse_form4(raw):
    """(dollars of open-market purchases 'P', reporting owner name)."""
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return 0.0, ""
    who = root.findtext(".//reportingOwner/reportingOwnerId/rptOwnerName") or ""
    usd = 0.0
    for t in root.iter("nonDerivativeTransaction"):
        if (t.findtext("./transactionCoding/transactionCode") or "").strip() != "P":
            continue
        try:
            sh = float(t.findtext("./transactionAmounts/transactionShares/value") or 0)
            px = float(t.findtext("./transactionAmounts/transactionPricePerShare/value") or 0)
        except ValueError:
            continue
        usd += sh * px
    return usd, who


# ================================================================= SEC helpers

def sec_tickers(cache):
    raw = cache.fetch("sec/company_tickers.json", "https://www.sec.gov/files/company_tickers.json",
                      max_age=7 * 86400)
    doc = json.loads(raw.decode())
    out = {}
    for r in doc.values():
        out.setdefault(r["ticker"].upper(), {"cik": int(r["cik_str"]), "title": r["title"]})
    return out


def sec_submissions(cache, cik, max_age=12 * 3600):
    raw = cache.fetch("sec/sub/CIK%010d.json" % cik,
                      "https://data.sec.gov/submissions/CIK%010d.json" % cik, max_age=max_age)
    return json.loads(raw.decode())


def _recent(sub, forms):
    r = sub.get("filings", {}).get("recent", {})
    keys = ("accessionNumber", "filingDate", "form", "primaryDocument", "reportDate")
    rows = [dict(zip(keys, vals)) for vals in zip(*(r.get(k, []) for k in keys))]
    return [x for x in rows if x["form"] in forms]


_SUFFIX = re.compile(r"\b(INC|INCORPORATED|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|PLC|"
                     r"HLDGS?|HOLDINGS?|GROUP|GRP|NEW|DEL|THE|CL|CLASS|COM|SHS|ORD|SA|NV|"
                     r"AG|LP|LLC|ADR|SPON(SORED)?|N\.?V|S\.?A|REIT|TR|TRUST|INTL|A|B|C)\b")


def norm_name(n):
    n = re.sub(r"[^A-Z0-9 ]", " ", (n or "").upper().replace("&", " AND "))
    n = _SUFFIX.sub(" ", n)
    return " ".join(n.split())


def name_index(tick):
    idx = {}
    for t, r in tick.items():
        k = norm_name(r["title"])
        if k and (k not in idx or len(t) < len(idx[k])):
            idx[k] = t
    return idx


# ================================================================= 13F

FUNDS_13F = [  # (CIK, name the SEC record must contain, label)
    (1067983, "BERKSHIRE HATHAWAY", "Berkshire Hathaway (Buffett)"),
    (1336528, "PERSHING SQUARE", "Pershing Square (Ackman)"),
    (1649339, "SCION", "Scion (Burry)"),
    (1656456, "APPALOOSA", "Appaloosa (Tepper)"),
    (1536411, "DUQUESNE", "Duquesne Family Office (Druckenmiller)"),
    (1040273, "THIRD POINT", "Third Point (Loeb)"),
    (1079114, "GREENLIGHT", "Greenlight (Einhorn)"),
    (1061768, "BAUPOST", "Baupost (Klarman)"),
    (1167483, "TIGER GLOBAL", "Tiger Global"),
    (1135730, "COATUE", "Coatue (Laffont)"),
    (1061165, "LONE PINE", "Lone Pine (Mandel)"),
    (1103804, "VIKING", "Viking Global (Halvorsen)"),
    (1709323, "HIMALAYA", "Himalaya (Li Lu)"),
    (1112520, "AKRE", "Akre Capital"),
    (1569205, "FUNDSMITH", "Fundsmith (Terry Smith)"),
    (1029160, "SOROS", "Soros Fund Management"),
    (921669, "ICAHN", "Icahn"),
]


def parse_13f_infotable(raw):
    """[(issuer name, cusip, value, put/call or '')] from a 13F information table."""
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return []
    out = []
    for it in root.iter():
        if not it.tag.endswith("infoTable"):
            continue
        g = {c.tag.split("}")[-1]: c for c in it}
        try:
            val = float((g.get("value").text or "0").strip())
        except (AttributeError, ValueError):
            continue
        out.append(((g["nameOfIssuer"].text or "").strip() if "nameOfIssuer" in g else "",
                    (g["cusip"].text or "").strip() if "cusip" in g else "",
                    val, ((g["putCall"].text or "").strip() if "putCall" in g else "")))
    return out


def funds_13f(cache, since, offline=False, log=print, funds=FUNDS_13F):
    """Snapshots: [{"date": filed, "actor": label, "weights": {sym: w}}]."""
    try:
        tick = sec_tickers(cache)
    except net.NetError as exc:
        log("13f: no SEC ticker map: %s" % exc)
        return []
    nidx = name_index(tick)
    snaps = []
    for cik, must, label in funds:
        try:
            sub = sec_submissions(cache, cik)
        except net.NetError as exc:
            log("13f %s: %s" % (label, exc))
            continue
        if must not in (sub.get("name") or "").upper():
            log("13f: CIK %d is %r, not %s; skipped" % (cik, sub.get("name"), must))
            continue
        filings = [f for f in _recent(sub, ("13F-HR", "13F-HR/A")) if f["filingDate"] >= since]
        for f in filings:
            if f["form"].endswith("/A"):
                continue  # amendments may be partial; the original is enough
            acc = f["accessionNumber"].replace("-", "")
            rel = "sec/13f/%s.json" % acc
            hit = cache.read(rel)
            if hit is None:
                if offline:
                    continue
                try:
                    idx = json.loads(net.get("https://www.sec.gov/Archives/edgar/data/%d/%s/"
                                             "index.json" % (cik, acc)).decode())
                    xmls = [i["name"] for i in idx["directory"]["item"]
                            if i["name"].lower().endswith(".xml")
                            and "primary_doc" not in i["name"].lower()]
                    if not xmls:
                        continue
                    xmls.sort(key=lambda n: ("info" not in n.lower(), n))
                    rows = parse_13f_infotable(net.get(
                        "https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (cik, acc, xmls[0])))
                except (net.NetError, KeyError, ValueError) as exc:
                    log("13f %s %s: %s" % (label, acc, exc))
                    continue
                hit = json.dumps(rows).encode()
                cache.write(rel, hit)
            agg = {}
            for name, cusip, val, pc in json.loads(hit.decode()):
                if pc:
                    continue
                sym = nidx.get(norm_name(name))
                if sym:
                    s = norm_ticker(sym)
                    if s:
                        agg[s] = agg.get(s, 0.0) + val
            tot = sum(agg.values())
            if tot > 0:
                snaps.append({"date": f["filingDate"], "actor": label,
                              "weights": {s: v / tot for s, v in agg.items()}})
    return snaps


# ================================================================= 13D activists

ACTIVISTS = [
    (921669, "ICAHN", "Carl Icahn"),
    (1791786, "ELLIOTT", "Elliott Investment Management"),
    (1517137, "STARBOARD", "Starboard Value"),
    (1345471, "TRIAN", "Trian (Peltz)"),
    (1418814, "VALUEACT", "ValueAct"),
    (1159159, "JANA", "Jana Partners"),
    (1336528, "PERSHING SQUARE", "Pershing Square (Ackman)"),
    (1040273, "THIRD POINT", "Third Point (Loeb)"),
]
FORMS_13D = ("SC 13D", "SCHEDULE 13D")


def activists_13d(cache, since, offline=False, log=print):
    try:
        tick = sec_tickers(cache)
    except net.NetError as exc:
        log("13d: no SEC ticker map: %s" % exc)
        return []
    by_cik = {}
    for t, r in tick.items():
        by_cik.setdefault(r["cik"], t)
    out = []
    for cik, must, label in ACTIVISTS:
        try:
            sub = sec_submissions(cache, cik)
        except net.NetError as exc:
            log("13d %s: %s" % (label, exc))
            continue
        if must not in (sub.get("name") or "").upper():
            log("13d: CIK %d is %r, not %s; skipped" % (cik, sub.get("name"), must))
            continue
        for f in _recent(sub, FORMS_13D):
            if f["filingDate"] < since:
                continue
            acc = f["accessionNumber"]
            nod = acc.replace("-", "")
            rel = "sec/13d/%s.txt" % nod
            try:
                head = cache.fetch(rel, "https://www.sec.gov/Archives/edgar/data/%d/%s/%s-index"
                                   "-headers.html" % (cik, nod, acc), offline=offline)
            except net.NetError:
                continue
            subj = subject_cik(head.decode("utf-8", "replace"))
            sym = norm_ticker(by_cik.get(subj)) if subj else None
            if sym:
                out.append(ev(f["filingDate"], sym, "buy", label, "activists_13d", None,
                              "new 5%+ stake"))
    return out


def subject_cik(header_text):
    m = re.search(r"SUBJECT COMPANY:.*?CENTRAL INDEX KEY:\s*(\d+)", header_text, re.S)
    if not m:
        m = re.search(r"&lt;SUBJECT-COMPANY&gt;.*?&lt;CIK&gt;\s*(\d+)", header_text, re.S)
    return int(m.group(1)) if m else None


# ================================================================= Dataroma

DATAROMA = "https://www.dataroma.com/m/g/portfolio.php?pct=0&o=c"


def parse_dataroma_grand(html):
    out = []
    for attrs, rows in tables(html):
        if attrs.get("id") != "grid":
            continue
        for d in table_dicts(rows):
            stock = d.get("Stock", "")
            m = re.match(r"^([A-Z][A-Z0-9.\-]{0,6})\s*-", stock)
            n = re.sub(r"[^\d]", "", d.get("Ownership count") or d.get("Ownership Count")
                       or d.get("No. of owners") or "")
            if m and n:
                out.append((norm_ticker(m.group(1)), int(n)))
    return out


def superinvestors(cache, offline=False, log=print, today=None):
    """Forward-only snapshot history kept in the cache, one per day."""
    today = today or dt.date.today().isoformat()
    rel = "dataroma/grand-%s.json" % today
    if cache.read(rel) is None and not offline:
        try:
            html = net.get(DATAROMA, headers={"User-Agent": "Mozilla/5.0 (Macintosh)"}).decode(
                "utf-8", "replace")
            rows = [r for r in parse_dataroma_grand(html) if r[0]]
            if rows:
                cache.write(rel, json.dumps(rows).encode())
            else:
                log("dataroma: page came back without the holdings table (%d bytes)" % len(html))
        except net.NetError as exc:
            log("dataroma: %s" % exc)
    return _snapshots(cache, "dataroma", "grand-", "Dataroma superinvestors", top=15)


def _snapshots(cache, folder, prefix, actor, top):
    d = os.path.join(cache.root, folder)
    snaps = []
    if not os.path.isdir(d):
        return snaps
    for f in sorted(os.listdir(d)):
        if not (f.startswith(prefix) and f.endswith(".json")):
            continue
        rows = json.loads(open(os.path.join(d, f), encoding="utf-8").read())
        rows = sorted(rows, key=lambda r: -r[1])[:top]
        tot = sum(r[1] for r in rows) or 1
        snaps.append({"date": f[len(prefix):-5], "actor": actor,
                      "weights": {r[0]: r[1] / tot for r in rows}})
    return snaps


# ================================================================= ARK

ARK_FUNDS = {
    "ARKK": "ARK_INNOVATION_ETF_ARKK_HOLDINGS.csv",
    "ARKQ": "ARK_AUTONOMOUS_TECH._&_ROBOTICS_ETF_ARKQ_HOLDINGS.csv",
    "ARKW": "ARK_NEXT_GENERATION_INTERNET_ETF_ARKW_HOLDINGS.csv",
    "ARKG": "ARK_GENOMIC_REVOLUTION_ETF_ARKG_HOLDINGS.csv",
    "ARKF": "ARK_BLOCKCHAIN_&_FINTECH_INNOVATION_ETF_ARKF_HOLDINGS.csv",
}
ARK_URL = "https://assets.ark-funds.com/fund-documents/funds-etf-csv/%s"


def parse_ark_csv(text):
    out = {}
    for row in csv.DictReader(io.StringIO(text)):
        sym = norm_ticker(row.get("ticker"))
        try:
            sh = float((row.get("shares") or "0").replace(",", ""))
            wt = float((row.get("weight (%)") or "0").replace("%", ""))
        except ValueError:
            continue
        if sym:
            out[sym] = {"shares": sh, "weight": wt, "date": row.get("date")}
    return out


def ark(cache, offline=False, log=print, today=None):
    """Daily snapshots; events = names whose share count rose >= 2% since the prior snapshot."""
    today = today or dt.date.today().isoformat()
    for fund, fname in ARK_FUNDS.items():
        rel = "ark/%s/%s.json" % (fund, today)
        if cache.read(rel) is None and not offline:
            try:
                txt = net.get(ARK_URL % urllib.parse.quote(fname),
                              headers={"User-Agent": "Mozilla/5.0 (Macintosh)"}).decode(
                    "utf-8", "replace")
                h = parse_ark_csv(txt)
                if h:
                    cache.write(rel, json.dumps(h).encode())
            except net.NetError as exc:
                log("ark %s: %s" % (fund, exc))
    out = []
    for fund in ARK_FUNDS:
        d = os.path.join(cache.root, "ark", fund)
        if not os.path.isdir(d):
            continue
        days = sorted(f for f in os.listdir(d) if f.endswith(".json"))
        prev = None
        for f in days:
            cur = json.loads(open(os.path.join(d, f), encoding="utf-8").read())
            if prev is not None:
                for s, h in cur.items():
                    p = prev.get(s, {}).get("shares", 0)
                    if h["shares"] > p * 1.02:
                        out.append(ev(f[:-5], s, "buy", "ARK " + fund, "ark", None,
                                      "new" if p == 0 else "+%.0f%% shares"
                                      % (100 * (h["shares"] / p - 1))))
                for s in prev:
                    if s not in cur:
                        out.append(ev(f[:-5], s, "sell", "ARK " + fund, "ark", None, "exited"))
            prev = cur
    return out


# ================================================================= strategies

MIN_PRICE = 5.0   # never copy into stocks under $5 (penny stocks, same rule as the desk)

class CopyEvents(Strategy):
    """Hold what the copied traders disclosed buying: each buy is held for
    `hold_days` calendar days after disclosure, or until the same actor
    discloses a sale. Up to `max_names`, weighted by log(dollar size)."""

    kind = "copy"

    def __init__(self, name, events, hold_days=90, max_names=12, min_actors=1,
                 description="", forward_only=False):
        self.name = name
        self.events = sorted(events, key=lambda e: e["date"])
        self.hold_days = hold_days
        self.max_names = max_names
        self.min_actors = min_actors
        self.description = description
        self.forward_only = forward_only
        super().__init__()

    def universe(self):
        return sorted({e["sym"] for e in self.events if e["side"] == "buy"})

    def reset(self):
        super().reset()
        self._k = 0
        self.live = {}   # (actor, sym) -> {"date", "usd"}

    def step(self, panel, i):
        day = panel.dates[i]
        while self._k < len(self.events) and self.events[self._k]["date"] <= day:
            e = self.events[self._k]
            key = (e["actor"], e["sym"])
            if e["side"] == "buy":
                self.live[key] = {"date": e["date"], "usd": e["usd"] or 15000}
            else:
                self.live.pop(key, None)
            self._k += 1
        cut = (dt.date.fromisoformat(day) - dt.timedelta(days=self.hold_days)).isoformat()
        for k in [k for k, v in self.live.items() if v["date"] < cut]:
            del self.live[k]
        score, actors = {}, {}
        for (actor, sym), v in self.live.items():
            px = panel.px(sym, i)
            if px is None or px < MIN_PRICE:
                continue
            score[sym] = score.get(sym, 0.0) + math.log10(max(v["usd"], 1000))
            actors.setdefault(sym, set()).add(actor)
        ranked = sorted((sc, s) for s, sc in score.items()
                        if len(actors[s]) >= self.min_actors)[::-1][:self.max_names]
        tot = sum(sc for sc, _ in ranked)
        if not tot:
            return {}
        n = max(len(ranked), 5)  # never put more than 20% in one name
        return {s: min(sc / tot, 1.0 / n * 2, 0.2) for sc, s in ranked}


class CopySnapshots(Strategy):
    """Consensus of the latest portfolio snapshot from each actor (13F,
    superinvestor lists): top `top` names by summed weight, held from the
    disclosure date; snapshots older than `stale_days` are dropped."""

    kind = "copy"
    rebalance_every = 5

    def __init__(self, name, snaps, top=10, stale_days=200, description="",
                 forward_only=False):
        self.name = name
        self.snaps = sorted(snaps, key=lambda s: s["date"])
        self.top = top
        self.stale_days = stale_days
        self.description = description
        self.forward_only = forward_only
        super().__init__()

    def universe(self):
        out = set()
        for s in self.snaps:
            top = sorted(s["weights"].items(), key=lambda kv: -kv[1])[:self.top * 2]
            out.update(k for k, _ in top)
        return sorted(out)

    def compute(self, panel, i):
        day = panel.dates[i]
        cut = (dt.date.fromisoformat(day) - dt.timedelta(days=self.stale_days)).isoformat()
        latest = {}
        for s in self.snaps:
            if s["date"] > day:
                break
            if s["date"] >= cut:
                latest[s["actor"]] = s
        score = {}
        for s in latest.values():
            for sym, w in s["weights"].items():
                if (panel.px(sym, i) or 0) >= MIN_PRICE:
                    score[sym] = score.get(sym, 0.0) + w
        ranked = sorted(((v, k) for k, v in score.items()), reverse=True)[:self.top]
        tot = sum(v for v, _ in ranked)
        return {k: min(v / tot, 0.2) for v, k in ranked} if tot else {}


def build_copy_strategies(cache_root, since, offline=False, log=print, sources=None):
    """Fetch every source (each isolated) and return (strategies, per-source counts)."""
    cache = net.Cache(cache_root, offline=offline)
    want = set(sources or ["congress_house", "congress_senate", "insiders", "funds_13f",
                           "activists_13d", "superinvestors", "ark"])
    got, counts = {}, {}

    def attempt(key, fn):
        if key not in want:
            return []
        try:
            r = fn()
        except Exception as exc:  # noqa: BLE001 - a broken source never stops the run
            log("source %s failed: %s" % (key, exc))
            r = []
        counts[key] = len(r)
        got[key] = r
        return r

    house = attempt("congress_house", lambda: congress_house(cache, since, offline, log))
    senate = attempt("congress_senate", lambda: congress_senate(cache, since, offline, log))
    ins = attempt("insiders", lambda: insiders(cache, since, offline, log))
    f13 = attempt("funds_13f", lambda: funds_13f(cache, since, offline, log))
    a13 = attempt("activists_13d", lambda: activists_13d(cache, since, offline, log))
    sup = attempt("superinvestors", lambda: superinvestors(cache, offline, log))
    arkev = attempt("ark", lambda: ark(cache, offline, log))

    out = []
    cong = house + senate
    if cong:
        out.append(CopyEvents("copy_congress", cong, hold_days=90, max_names=15,
                              description="Stocks members of Congress disclosed buying "
                                          "(House + Senate PTRs), held 90 days after "
                                          "disclosure or until they disclose a sale."))
        pel = [e for e in cong if "pelosi" in e["actor"].lower()]
        if pel:
            out.append(CopyEvents("copy_pelosi", pel, hold_days=180, max_names=8,
                                  description="Nancy Pelosi's disclosed stock buys, "
                                              "held 180 days or until a disclosed sale."))
    if ins:
        out.append(CopyEvents("copy_insiders", ins, hold_days=90, max_names=15,
                              description="Open-market insider purchases of $100k+ (SEC "
                                          "Form 4), held 90 days after the filing."))
        out.append(CopyEvents("copy_insider_clusters", ins, hold_days=60, max_names=10,
                              min_actors=2,
                              description="Stocks where 2+ different insiders bought in "
                                          "the last 60 days (cluster buying)."))
    if f13:
        out.append(CopySnapshots("copy_13f_funds", f13, top=12,
                                 description="Consensus of the latest 13F holdings of %d "
                                             "famous funds (Buffett, Ackman, Burry, Tepper, "
                                             "Druckenmiller...), from each filing date."
                                             % len({s["actor"] for s in f13})))
    if a13:
        out.append(CopyEvents("copy_activists", a13, hold_days=180, max_names=10,
                              description="New 5%+ activist stakes (Schedule 13D) by Icahn, "
                                          "Elliott, Starboard, Trian, ValueAct and others, "
                                          "held 180 days."))
    if sup:
        out.append(CopySnapshots("copy_superinvestors", sup, top=15, stale_days=30,
                                 forward_only=True,
                                 description="Dataroma's most-owned stocks across ~80 "
                                             "superinvestor portfolios."))
    if arkev:
        out.append(CopyEvents("copy_ark", arkev, hold_days=30, max_names=10,
                              forward_only=True,
                              description="What Cathie Wood's ARK ETFs added in the last "
                                          "30 days (from their daily holdings files)."))
    return out, counts

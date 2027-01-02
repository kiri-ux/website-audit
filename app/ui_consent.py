"""
The consent scan, in full.

WHY THIS EXISTS
---------------
Nine checkpoints are a summary of the consent scan. They are not the scan. The
scanner learns which CMP is installed and what evidence matched it, which GTM
containers are on the page, what Consent Mode defaults to, every tracker that
fired and exactly when relative to consent, which of the client's bought
products are actually present, and how each targeted state's law comes out —
and until this build every bit of that was computed and thrown away the moment
nine findings were derived from it.

That is most of what the standalone scanner puts on screen. This page is that
screen, reading the stored scan.

WHAT IT WILL NOT DO
-------------------
It will not say "compliant". The scanner's own README is right about this: a
scan sees one browser, one location, one moment. It reports what fired and what
the law asks for, and a human decides. Every heading here is a description of
evidence, not a verdict on liability.

An absent field renders as absent. A scan that ran in basic mode says so at the
top and the browser-only sections say why they are empty, because a blank
"Pre-consent tags" table and a clean one look identical and mean opposite
things.
"""
from __future__ import annotations

import json

from .ui import _shell, e, _fmt_when, _ext_version
from engine.report import extension_link as _ext_link

# Severity words the scanner uses on a pre-consent row, worst first. Used for
# ordering and for the chip color; anything unrecognized sorts last and reads
# as informational, because inventing a severity for a word we do not know is
# how a scanner starts overstating its case.
# A real middle dot, so it survives escaping. "&middot;" inside a string that
# then goes through e() comes out as the literal five characters.
_DOT = " \u00b7 "

_SEV = {"critical": 0, "high": 1, "ungated": 1, "medium": 2, "warning": 2,
        "low": 3, "info": 4, "informational": 4}


def _gpc_states(states) -> list:
    """Which of these states require Global Privacy Control to be honored."""
    try:
        from engine.consent.state_checks import STATE_CHECKS
    except Exception:  # noqa: BLE001
        return []
    return [str(s).upper() for s in states
            if (STATE_CHECKS.get(str(s).upper()) or {}).get("gpc")]


def _chip(text, kind="neutral"):
    cls = {"bad": "amark--no", "hold": "amark--hold",
           "ok": "amark--ok"}.get(kind, "")
    return f"<span class='amark {cls}'>{e(text)}</span>"


# ---------------------------------------------------------------- hover help
#
# THE DEFINITIONS WERE THE PROBLEM, NOT THE ABSENCE OF THEM.
#
# Every term here needed explaining and none of them needed explaining twice.
# Written out as prose under each heading they turned a page of evidence into
# a page of glossary, and the evidence — which is the only reason anyone opens
# this — stopped being findable. Same answer the audit form arrived at: put
# them on an `i`, there when somebody wants one and gone when they don't.
#
# Short on purpose. A tooltip somebody has to read twice is a paragraph in a
# small box.
_DEFS = {
    "cmp": "Consent Management Platform — the software behind the cookie "
           "banner. OneTrust, Cookiebot, Osano and the rest. It is what "
           "records a visitor's choice and tells the tags about it.",
    # THE TILE ASKED A DIFFERENT QUESTION FROM THE ONE THE DEFINITION
    # ANSWERED. "Banner on load" borrowed the CMP definition, so hovering it
    # explained what a consent platform is — true, already said one tile to
    # the left, and not the thing the number under the cursor means.
    "banner": "Whether a consent banner was actually VISIBLE when the page "
              "finished loading. A platform can be installed and still show "
              "nobody a banner — wrong trigger, a geo rule, a broken "
              "script — and a banner nobody sees gates nothing.",
    "gtag_outside": "A Google tag switched on by a line of code in the "
                    "site's own pages while a Tag Manager container is also "
                    "installed. Google is ending support for that "
                    "combination; the tag stops collecting once the change "
                    "reaches the container. Read from this page's source, so "
                    "a call loaded from an external script file, or living "
                    "on a template this scan did not visit, is not covered.",
    "gtm": "Google Tag Manager. One container script on the page that loads "
           "every other tag, so gating the container is how you gate them "
           "all at once.",
    "gtm_event": "The dataLayer event the CMP fires once a visitor chooses. "
                 "It is the trigger you hang the tags off, so it is the one "
                 "detail you need before you can gate anything.",
    "consent_mode": "Google's Consent Mode. The site declares a default "
                    "state — usually denied — before any tag loads, and "
                    "updates it when the visitor chooses. Without a default, "
                    "Google tags run as if consent was given.",
    "gpc": "Global Privacy Control. A browser signal that says 'treat me as "
           "opted out'. Twelve states require a site to honor it, and no "
           "banner click is involved — the browser sends it on every "
           "request.",
    "pre_consent": "Requests the page made before anyone agreed to anything. "
                   "This is the section that decides whether the banner is "
                   "doing its job or decorating a page that tracks anyway.",
    "denied_ping": "A Google request carrying gcs= in a denied state. It is "
                   "cookieless and carries no identifier, so it is correct "
                   "behavior, not a violation — which is why it is marked "
                   "informational rather than counted as a fire.",
    "ungated": "Fired with no consent mechanism on the page at all. The "
               "finding is the missing banner, not this one tag.",
    "reject": "Whether the scan found a Reject control, clicked it on a "
              "fresh load, and watched what happened next. A fresh load "
              "matters: after an Accept the CMP has written a cookie, and a "
              "Reject click then tests a different state from the one a "
              "first-time visitor sees.",
    "optout": "A 'Do Not Sell or Share My Personal Information' style link. "
              "Several states expect one, and it is a text match on the "
              "rendered page — presence only, not whether it works.",
    "state": "Derived from the geographic targeting on this audit. Only the "
             "states this client actually sells in are checked, because a "
             "statute they are not subject to is not a finding.",
    "product": "A product on the client's account, and whether its pixel "
               "was seen firing. A pixel they pay for that never fires is "
               "money going nowhere, and it is invisible to a scan that only "
               "reports what it found.",
    "configured": "No request was observed, but the vendor's fingerprint is "
                  "in the page source or in the published GTM container. "
                  "That is a firing problem, not a missing install.",
    "mode": "Full means a real browser loaded the page, watched the network "
            "and clicked the banner. Basic means raw HTML only — the "
            "banner, Consent Mode and pre-consent behavior were never "
            "tested, so their sections are empty for want of a browser, not "
            "for want of a problem.",
    "verdict": "The scanner's one-line read on what to do next. It is a "
               "description of evidence, never a statement about liability.",
}


def _t(key, label=""):
    """A term with its definition on an `i`, using the shell's .tip style."""
    d = _DEFS.get(key)
    if not d:
        return e(label)
    return (f"{e(label)}<i class='tip' tabindex='0' "
            f"data-tip=\"{e(d)}\">i</i>" if label
            else f"<i class='tip' tabindex='0' data-tip=\"{e(d)}\">i</i>")


def _copy(text, label="copy"):
    """A copy-to-clipboard button, same shape the audit page uses."""
    return (f"<button class='del' type='button' onclick=\"navigator.clipboard"
            f".writeText('{e(text)}');this.textContent='copied'\">"
            f"{e(label)}</button>")


def _sev_kind(sev):
    s = str(sev or "").lower()
    if s in ("critical", "high", "ungated"):
        return "bad"
    if s in ("medium", "warning", "low"):
        return "hold"
    return "neutral"


# US tile map (12 columns): state, row, column
_TILES = [(s_, r, c) for r, row in enumerate((
    "AK0 ME11", "VT10 NH11", "WA1 ID2 MT3 ND4 MN5 IL6 WI7 MI8 NY9 RI10 MA11",
    "OR1 NV2 WY3 SD4 IA5 IN6 OH7 PA8 NJ9 CT10", "CA1 UT2 CO3 NE4 MO5 KY6 WV7 VA8 MD9 DE10",
    "AZ2 NM3 KS4 AR5 TN6 NC7 SC8 DC9", "OK4 LA5 MS6 AL7 GA8", "HI0 TX4 FL9"))
    for s_, c in ((t[:2], int(t[2:])) for t in row.split())]

_FOLD_ICON = {
    "Cookie banner": ("M12 3a9 9 0 1 0 9 9 4 4 0 0 1-4-4 4 4 0 0 1-5-5zM8.5 11.5h.01M12 16h.01M15.5 13.5h.01", "#B7791F"),
    "Tag Manager setup": ("M20.6 13.4l-7.2 7.2a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8zM7.5 7.5h.01", "#0066B3"),
    "Tracking before they say OK": ("M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z", "#C0392B"),
    "Tracking after they say no": ("M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM5.6 5.6l12.8 12.8", "#A6192E"),
    "Tracking that ignores their opt-out": ("M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10zM4 4l16 16", "#7B3FA0"),
    "Tracking that waits for OK": ("M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2", "#1E8A4C"),
    "Pixels for what they bought": ("M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 12h.01", "#0066B3"),
    "Pages scanned": ("M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9zM14 3v6h6M8 13h8M8 17h5", "#5B6678"),
}


def _checklist(rows):
    """[label, chip, detail] rows as a checklist: a tick/cross circle, the label, its state, the detail under it."""
    import re
    out = []
    for label, chip, detail in rows:
        k = "ok" if "amark--ok" in chip else "bad" if "amark--no" in chip else "na"
        mark = {"ok": "&#10003;", "bad": "&#10005;"}.get(k, "&ndash;")
        det = "" if re.fullmatch(r"\s*(&mdash;|\u2014|-)?\s*", detail or "") else detail
        out.append(f"<div class='vck'><i class='si si--{k}'>{mark}</i><div class='vck-x'>"
                   f"<div class='vck-l'>{label}</div>" + (f"<div class='vck-d'>{det}</div>" if det else "")
                   + f"</div>{chip}</div>")
    return f"<div class='vcks'>{''.join(out)}</div>"


def _sec(title, body, note="", tip=None, fold=False, count="", hover=""):
    """
    One section. Empty body means the section is not rendered at all.

    `fold=True` renders the whole thing as a closed <details>. THIS IS THE
    PAGE'S ORGANIZING RULE, not a styling option: everything below the work
    order is EVIDENCE — the URLs, the per-page walk, the container contents —
    and evidence is what you open when you doubt a conclusion, not what you
    read on the way to one. Nine tables printed flat made a reader who knows
    nothing about tag management scroll past all of it looking for "so what do
    I do", which is the only question they came with.

    A folded section still says how many rows are inside, because a closed box
    with an unknown quantity behind it is a box nobody opens. `count` is
    markup, so a summary can carry a badge as well as a number.

    The note is ONE LINE now. Each of these was a short paragraph explaining
    both what the table is and why it matters, and stacked down the page they
    read as a wall of grey the eye learned to skip — including the two lines
    that actually changed how you read the table under them. The "what it is"
    half moved onto the heading's `i`; the line that survives is the half that
    tells you how to read the rows.
    """
    if not body:
        return ""
    # THE HEADING AND ITS LINE ARE ONE THING.
    #
    # A 34px gap above the heading, 10px below it, then another 8px below the
    # note put three separate gaps between the reader and the table — down a
    # page of nine sections that is most of the scrolling. They are one block
    # now, with the air on the OUTSIDE of it where it does the job headings
    # need air to do.
    if fold:
        # kiri 1/2 "prettier/flashier": tinted icon circle like the tiles, hover on the whole row, round arrow
        _ic, _col = _FOLD_ICON.get(title, ("M4 6h16M4 12h16M4 18h10", "#0066B3"))
        _d = _DEFS.get(tip) if tip else ""
        return (f"<details class='cfold'><summary style='--tc:{_col}'"
                + (f" data-tip=\"{e(_d)}\"" if _d else "") + ">"
                f"<i class='cfold-i'><svg viewBox='0 0 24 24'><path d='{_ic}'/></svg></i>"
                f"<span class='cfold-t'>{e(title)}</span>"
                # `count` is MARKUP, not text. It carries the container id
                # and the ownership badge, and escaping it printed the badge's
                # HTML across the summary line. Callers escape what they pass.
                + (f"<span class='cfold-n'>{count}</span>" if count else "")
                + "<b class='cfold-x'><svg viewBox='0 0 24 24'><path d='M6 9l6 6 6-6'/></svg></b>"
                + "</summary><div class='cfold-b'>"
                + (f"<div class='csec-note'>{note}</div>" if note else "")
                + body + "</div></details>")
    if hover:  # kiri 1/2: extra lines go in the heading's hover, not under it
        _d = " ".join(x for x in (_DEFS.get(tip) if tip else "", hover) if x)
        return (f"<div class='csec'><h2>{e(title)}<i class='tip' tabindex='0' data-tip=\"{e(_d)}\">i</i></h2>"
                + (f"<div class='csec-note'>{note}</div>" if note else "") + "</div>" + body)
    return (f"<div class='csec'><h2>{e(title)}"
            + (_t(tip) if tip else "") + "</h2>"
            + (f"<div class='csec-note'>{note}</div>" if note else "")
            + "</div>" + body)


def _rows(headers, rows, widths=None):
    """
    A table.

    HEADERS ARE MARKUP, NOT TEXT. They were escaped, which was right when they
    were words and wrong the moment one of them carried a definition marker —
    the first header with a tooltip on it printed its own HTML across the top
    of the table. Callers pass strings they have already escaped.

    `widths` pins the column proportions. Without it the browser gives a column
    of URLs whatever the longest one asks for and squeezes the names that
    matter into two characters.
    """
    if not rows:
        return ""
    cols = ("<colgroup>"
            + "".join(f"<col style='width:{w}'>" for w in widths)
            + "</colgroup>") if widths else ""
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
                   for r in rows)
    return (f"<div style='overflow-x:auto'><table style='table-layout:fixed'>"
            f"{cols}<thead><tr>{head}</tr></thead><tbody>{body}</tbody>"
            f"</table></div>")


def _trackers(items, page_col=False):
    """
    The fired-tag list, in the standalone scanner's shape.

    BADGE FIRST, EVIDENCE ATTACHED.

    As a four-column table the severity sat in column three and the URL in
    column four, so reading "is this a problem" meant crossing the row and
    back. The original tool puts the badge hard against the vendor name with
    the request underneath it, which is one glance instead of three — and it
    is the same object the product cards already use, so the two halves of
    this page stop looking like two different products.
    """
    # THE SAME TAG TWICE IS ONE FINDING.
    #
    # A page that loads fbevents.js three times produced three identical rows
    # — same vendor, same URL, same page — and a reader's first question was
    # "what are these", which is the right question about a list that repeats
    # itself for no stated reason. One row, with the count, says the same
    # thing and can be read.
    seen = {}
    for t in items:
        k = (t.get("_page"), t.get("vendor"), (t.get("url") or "")[:220])
        if k in seen:
            seen[k]["_n"] = seen[k].get("_n", 1) + 1
        else:
            seen[k] = {**t, "_n": 1}
    out = []
    for t in sorted(seen.values(), key=lambda x: (_SEV.get(
            str(x.get("severity") or "").lower(), 9),
            str(x.get("_page") or ""), str(x.get("vendor") or ""))):
        sev = str(t.get("severity") or "recorded").lower()
        kind = {"bad": "bad", "hold": "warn"}.get(_sev_kind(sev), "neutral")
        bits = []
        if t.get("_page"):
            bits.append(f"<span class='vsrc'>{e(t['_page'])}</span>")
        if t.get("note"):
            bits.append(f"<span class='vev'>{e(t['note'])}</span>")
        out.append(
            f"<li><span class='vb vb--{kind}'>"
            f"{e(sev if sev != 'recorded' else 'recorded')}</span>"
            f"<div><b>{e(t.get('vendor') or '?')}</b>"
            + (f"<span class='vcount'>&times;{t['_n']}</span>"
               if t.get("_n", 1) > 1 else "") + " "
            + " ".join(bits)
            + (f"<div class='vurl'>{e((t.get('url') or '')[:220])}</div>"
               if t.get("url") else "")
            + "</div></li>")
    if not out:
        return ""
    return f"<div class='vprodc'><ul>{''.join(out)}</ul></div>"


def _tag(items, page):
    """Stamp each tracker with the page it was seen on, for the merged table."""
    for it in items or []:
        d = dict(it)
        d["_page"] = page
        yield d


# A TOOLTIP INSIDE A CLIPPED BOX IS HALF A TOOLTIP.
#
# `.stat` carries overflow:hidden so its accent bar cannot poke out of the
# rounded corner, which also clipped every definition bubble on a tile at the
# tile's own edge — the hover worked and showed four words of it. Rounding the
# bar directly means the clip is not needed here.
_PAGE_CSS = ("<style>"
             # ---- density -------------------------------------------------
             #
             # THE OG QUOTE TOOL WAS SHARPER, AND THIS IS WHY.
             #
             # Every surface here was inheriting the dashboard's spacing, and
             # the dashboard is six cards on a screen where air IS the design.
             # This page is nine tables of evidence: 22px card padding, 15px
             # table cells and three stacked gaps per heading turned a dense
             # document into two and a half screens of mostly nothing, and
             # scrolling past white space is how you lose the row that
             # mattered. Tighter throughout, and only on this page.
             ".wrap{padding-top:12px}"
             ".card{padding:13px 16px}"
             "table{margin-top:0;font-size:13.5px}"
             "th{padding:9px 12px;font-size:12.5px}"
             "td{padding:9px 12px}"
             ".csec{margin:20px 0 7px}"
             ".csec h2{margin:0;font-size:12px}"
             ".csec-note{font-size:12.5px;color:var(--ink2);margin-top:3px;"
             "line-height:1.5}"
             ".stats{gap:10px;margin-top:10px}"
             ".stat{padding:11px 13px}"
             ".stat .n{font-size:22px}"
             # ---- the definition marker -----------------------------------
             #
             # It sat a full 6px off the word, at the same size as the body
             # text it followed, on a line of 12px uppercase — so it read as a
             # stray character rather than a control. Smaller, closer, and
             # lifted to the cap height of the text it belongs to.
             ".tip{width:13px;height:13px;font-size:9px;margin-left:4px;"
             "vertical-align:2px}"
             ".csec h2 .tip{text-transform:none;letter-spacing:0;"
             "vertical-align:1px}"
             "th .tip{border-color:rgba(255,255,255,.4);color:#fff;"
             "background:transparent}"
             "th .tip:hover{border-color:#fff;color:#fff}"
             # A TOOLTIP INSIDE A CLIPPED BOX IS HALF A TOOLTIP.
             #
             # `.stat` carries overflow:hidden so its accent bar cannot poke
             # out of the rounded corner, which also clipped every definition
             # bubble at the tile's own edge. Rounding the bar directly means
             # the clip is not needed — and the hovered tile has to paint
             # above the one beside it, or the next tile draws over the
             # bubble that just escaped.
             ".stat{overflow:visible}"
             ".stat::before{border-radius:10px 0 0 10px}"
             ".stat:hover{z-index:5}"
             ".stat .k{display:flex;align-items:center;gap:4px}"
             # ---- the steps row -------------------------------------------
             #
             # "Accept clicked: no" as a washed amber pill, three times, said
             # something true in the visual language of a warning — and two of
             # the three were not warnings, they were the correct result on a
             # site with no banner to click. Pills are for states that differ
             # from each other; these differ only by yes and no, so they get a
             # tick or a cross and no fill at all.
             ".vstep{display:inline-flex;align-items:center;gap:6px;"
             "font-size:12.5px;color:var(--ink2);margin-right:18px;"
             "white-space:nowrap}"
             ".vstep i{width:15px;height:15px;border-radius:50%;flex:none;"
             "display:inline-flex;align-items:center;justify-content:center;"
             "font-style:normal;font-size:9px;font-weight:700;color:#fff}"
             ".vstep--y i{background:var(--good)}"
             ".vstep--n i{background:#b9c4d2}"
             # ---- the standalone scanner's product cards ------------------
             #
             # Lifted from the original Site Scanner, badges and all: a
             # bordered card per product, a dashed rule under its header, and
             # every pixel a flex row whose STATUS COMES FIRST. The badge next
             # to the name is the whole trick — in the table version the
             # status sat in column three and the name in column one, so
             # joining them cost a trip across the page.
             ".vprodc{border:1px solid var(--line);border-radius:8px;"
             "background:#fff;margin:0 0 9px}"
             ".vprodh{display:flex;align-items:center;gap:9px;padding:8px 12px;"
             "border-bottom:1px dashed var(--line);font-size:14px}"
             ".vprodc ul{list-style:none;margin:0;padding:2px 12px 6px}"
             ".vprodc li{font-size:13.5px;padding:7px 0;display:flex;gap:10px;"
             "align-items:baseline;border-bottom:1px dashed var(--line)}"
             ".vprodc li:last-child{border-bottom:none}"
             ".vprodc li > div{min-width:0}"
             # BADGES, NOT PILLS. Condensed, uppercase, squared-off — the same
             # object the original used, so a screen from one tool and a
             # screen from the other read as the same product.
             ".vb{font-weight:700;font-size:11px;letter-spacing:.06em;"
             "text-transform:uppercase;border-radius:5px;padding:3px 8px;"
             "white-space:nowrap;flex:none}"
             ".vb--ok{background:#E7F4ED;color:#1F7A4D}"
             ".vb--warn{background:#FBF1D9;color:#9A6A00}"
             ".vb--bad{background:#F9E7E5;color:#B3261E}"
             ".vb--neutral{background:#E8F1F8;color:#0066B3}"
             ".vcount{background:#E8F1F8;color:#0066B3;border-radius:4px;"
             "font-size:12px;font-weight:700;padding:2px 8px}"
             ".vev{font-size:12.5px;color:var(--muted)}"
             ".vsrc{font-size:10.5px;font-weight:700;letter-spacing:.06em;"
             "border:1.5px solid var(--blue);color:var(--blue);"
             "border-radius:4px;padding:1px 6px;white-space:nowrap}"
             ".vurl{color:var(--muted);font:11.5px ui-monospace,"
             "SFMono-Regular,Menlo,monospace;word-break:break-all;"
             "margin-top:3px}"
             # ---- two columns where one was half empty -------------------
             #
             # A list of five short rows was rendered at the full width of a
             # 1400px screen, so two thirds of the block was white and the
             # sections either side of it drifted a screen apart. These lists
             # are narrow by nature — a badge, a name, a URL — so they get a
             # column that fits them and pair up when there is room.
             ".vgrid{display:grid;gap:12px;"
             "grid-template-columns:repeat(auto-fit,minmax(430px,1fr));"
             "align-items:start}"
             ".vgrid > *{min-width:0}"
             # ---- ownership ----------------------------------------------
             ".vown{font-weight:700;font-size:10.5px;letter-spacing:.06em;"
             "text-transform:uppercase;border-radius:4px;padding:2px 7px;"
             "white-space:nowrap}"
             ".vown--vici{background:var(--navy);color:#fff}"
             ".vown--client{background:#EDE3F5;color:#5B2B77}"
             ".vown--hold{background:#FDF6EC;color:#8A5D05}"
             # ---- per-page detail ----------------------------------------
             ".vpage{border:1px solid var(--line);border-radius:8px;"
             "background:#fff;margin:0 0 8px}"
             ".vpage > summary{cursor:pointer;padding:9px 12px;"
             "display:flex;align-items:center;gap:9px;flex-wrap:wrap;"
             "font-size:13.5px;list-style:none}"
             ".vpage > summary::-webkit-details-marker{display:none}"
             ".vpage > summary::before{content:'\\25b8';color:var(--muted);"
             "font-size:11px;transition:transform .12s}"
             ".vpage[open] > summary::before{transform:rotate(90deg)}"
             ".vpage[open] > summary{border-bottom:1px dashed var(--line)}"
             ".vpage .vbody{padding:4px 12px 8px}"
             ".vpage .vprodc{border:0;margin:0}"
             # A PRODUCT ROW IS A GROUP HEADER, NOT A ROW WITH EMPTY CELLS.
             #
             # It carried a name and a count and left State and Evidence
             # blank, so two thirds of every product row was white — and with
             # four products that is a lot of the section. Tinting it says
             # "heading", and the emptiness stops reading as missing data.
             "tr:has(.vprod) td{background:#f4f7fb;font-size:13px}"
             "tr:has(.vprod):hover td{background:#eef3f9}"
             # ---- folded evidence sections --------------------------------
             #
             # A closed section has to look like a thing you can open, and it
             # has to say how much is behind it. A bare triangle next to a
             # heading reads as decoration.
             ".cfold{border:1px solid var(--line);border-radius:9px;"
             "background:#fff;margin:9px 0}"
             ".cfold > summary{cursor:pointer;padding:11px 14px;display:flex;"
             "align-items:center;gap:9px;list-style:none;font-size:12px;"
             "font-weight:700;letter-spacing:.07em;text-transform:uppercase;"
             "color:var(--ink2)}"
             ".cfold > summary::-webkit-details-marker{display:none}"
             ".cfold > summary::before{content:'\\25b8';color:var(--muted);"
             "font-size:11px;transition:transform .12s;flex:none}"
             ".cfold[open] > summary::before{transform:rotate(90deg)}"
             ".cfold[open] > summary{border-bottom:1px solid var(--line-2)}"
             ".cfold > summary:hover{background:#f7f9fc}"
             ".cfold-t{flex:1 1 auto;min-width:0}"
             ".cfold-n{font-weight:600;font-size:11px;letter-spacing:.02em;"
             "text-transform:none;color:var(--muted);background:var(--bg-2);"
             "border-radius:20px;padding:2px 9px;flex:none}"
             ".cfold-b{padding:10px 14px 13px}"
             ".cfold-b > .csec-note{margin:0 0 8px}"
             # ---- the issue list ------------------------------------------
             #
             # THE ONE BLOCK SOMEBODY WHO KNOWS NOTHING CAN READ.
             #
             # Severity as a colored rail down the left, the problem in a
             # plain sentence, who fixes it as a badge, and the technical
             # detail behind a disclosure. Nobody has to know what a container
             # or a pre-consent fire is to work out what is wrong and whose
             # job it is — which is the entire ask.
             #
             # THREE TO A ROW. Full-width rows put one short sentence across
             # 1900 pixels and pushed the fifth item off the bottom of the
             # screen, so a list of five problems read as a scroll rather than
             # as a set you can take in at once. Three columns fit the whole
             # work order above the fold and give each sentence a comfortable
             # measure instead of a 200-character line.
             ".gfx{margin-top:9px;padding:6px 14px;font-size:13px}.gfx.on{background:#E3F5EA!important;color:#1E6B3F!important;box-shadow:none;opacity:1}"
             ".gsay{display:flex;align-items:center;gap:12px;margin:0 0 12px;padding:12px 16px;border-radius:16px;background:#fff;"
             "border:1px solid var(--line);box-shadow:0 1px 2px rgba(16,24,40,.05)}.gsay>div{flex:1;display:flex;flex-direction:column;gap:2px}"
             ".gsay b{color:var(--navy);font-size:14px}.gsay span{color:var(--muted);font-size:12.5px}"
             ".gsi{display:grid;place-items:center;flex:none;width:36px;height:36px;border-radius:50%;background:#E3F5EA;color:#1E8A4C;font-style:normal}"
             ".gsi svg{width:22px;height:22px}.gsi .clks{stroke:#F1B434;transform-origin:12px 4px}"
             ".gsi.go .clkl{transform-origin:8px 19px;animation:clkL 1.1s ease-out 1}.gsi.go .clkr{transform-origin:16px 19px;animation:clkR 1.1s ease-out 1}"
             ".gsi.go .clks{animation:clkS 1.1s ease-out 1}"
             "@keyframes clkL{0%{transform:rotate(-14deg)}45%{transform:rotate(4deg)}60%,100%{transform:rotate(0)}}"
             "@keyframes clkR{0%{transform:rotate(14deg)}45%{transform:rotate(-4deg)}60%,100%{transform:rotate(0)}}"
             "@keyframes clkS{0%,40%{opacity:0;transform:scale(.4)}60%{opacity:1;transform:scale(1.2)}100%{opacity:1;transform:scale(1)}}"
             ".gsay.bad .gsi{background:#FDECEC;color:#b42318}.gsi b{font-size:17px;color:inherit}"
             ".gun{padding:6px 14px;font-size:13px}"
             ".vfixed{margin-top:12px}.vfixed>summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:10px;"
             "padding:10px 14px;border-radius:16px;background:#fff;border:1px solid var(--line);font-weight:600;color:var(--navy)}"
             ".vfixed>summary::-webkit-details-marker{display:none}.vfixed>summary span{margin-left:auto;background:#DDF3E6;color:#1E6B3F;"
             "border-radius:999px;padding:2px 10px;font-size:12px}.vfixed .si{width:28px;height:28px;border-radius:50%;display:grid;"
             "place-items:center;font-style:normal;font-size:13px}.vfixed[open]>summary{margin-bottom:9px}.vfixed .vi{opacity:.75}"
             ".vissues{margin-top:9px;background:#fff;border-radius:16px;"
             "box-shadow:var(--shadow);overflow:hidden;counter-reset:vi}"
             ".vi{cursor:pointer}.vi-dd{cursor:auto}"
             ".vi{position:relative;padding:0 0 0 58px;border-top:1px solid var(--line-2);"
             "counter-increment:vi;--vc:var(--blue)}"
             ".vi:first-child{border-top:0}"
             ".vi::before{content:counter(vi);position:absolute;left:18px;top:15px;"
             "width:26px;height:26px;border-radius:50%;display:flex;align-items:center;"
             "justify-content:center;font:600 12.5px Poppins,sans-serif;color:var(--vc);"
             "background:color-mix(in srgb,var(--vc) 13%,#fff)}"
             ".vi--bad{--vc:var(--critical)}"
             ".vi--warn{--vc:#B7791F}"
             # The owner badge sat to the RIGHT of the text, which works on a
             # full-width row and strands it in a card. It goes above the
             # title now: who owns this is the first thing to know about an
             # item, and it is the only part of the card that is the same
             # shape every time, so it reads as a column when they line up.
             ".vi-h{display:flex;align-items:flex-start;gap:14px;padding:14px 60px 14px 0}"
             ".vi-h .vown{order:2;flex:none;margin-top:2px}"
             ".vi-x{min-width:0;width:100%}"
             ".vi-t{font-size:14.5px;font-weight:700;line-height:1.35;"
             "color:var(--ink);text-wrap:balance}"
             ".vi-s{font-size:13px;color:var(--ink2);line-height:1.55;"
             "margin-top:3px}"
             ".vi-w{font-size:13px;line-height:1.55;margin-top:6px;"
             "color:var(--ink)}"
             ".vi-w b{font-weight:700}"
             ".vi-d{margin:0 18px 0 0;font-size:12.5px}"
             ".vi-d[open]{padding-bottom:12px}"
             ".vi .vi-d > summary{position:absolute;right:18px;top:11px;width:34px;height:34px;"
             "border-radius:50%;display:flex;align-items:center;justify-content:center;"
             "padding:0;color:var(--muted);background:var(--surface);border:1px solid var(--line)}"
             ".vi .vi-d > summary:hover{color:var(--blue)}"
             ".vi .vi-d > summary::before,.vi .vi-d[open] > summary::before{content:none}"
             ".vi .vi-d > summary svg{width:17px;height:17px;transition:transform .2s var(--ease)}"
             ".vi .vi-d[open] > summary svg{transform:rotate(180deg)}"
             ".vi-d > summary{cursor:pointer;color:var(--blue);"
             "font-weight:600;list-style:none;padding:2px 0}"
             ".vi-d > summary::-webkit-details-marker{display:none}"
             ".vi-d > summary::before{content:'\\25b8 ';font-size:10px}"
             ".vi-d[open] > summary::before{content:'\\25be '}"
             ".vi-d .vi-dd{color:var(--ink2);line-height:1.6;padding:6px 0 2px;"
             "border-top:1px solid var(--line-2);margin-top:5px}"
             ".vi-d code{font-size:11.5px;word-break:break-all}"
             # The state, as a pill, at the head of the sentence it is the
             # subject of. "Certain states require…" made the reader ask
             # which, when the answer was three words away.
             ".vstate{display:inline-block;font-weight:700;font-size:11px;"
             "letter-spacing:.07em;background:var(--navy);color:#fff;"
             "border-radius:4px;padding:1px 7px;margin-right:5px;"
             "vertical-align:1px}"
             ".vi-none{border:1px solid var(--line);border-left:4px solid "
             "var(--good);border-radius:9px;background:#fff;padding:13px 15px;"
             "font-size:13.5px;line-height:1.6;margin-top:9px}"
             # ---- the state-law panel -------------------------------------
             #
             # One card per state rather than one flat table of every row for
             # every state. A reader asks "are we OK in California", and the
             # answer to that question is a card, not four rows they have to
             # gather themselves out of twenty.
             # THREE PER ROW. auto-fit gave two fat cards on a wide screen
             # and pushed the third onto a row of its own, so the panel read
             # as "two states matter and one is an afterthought".
             ".vlaws{display:grid;gap:10px;margin-top:9px;"
             "grid-template-columns:repeat(3,minmax(0,1fr))}"
             "@media (max-width:1080px){.vlaws{"
             "grid-template-columns:repeat(2,minmax(0,1fr))}}"
             "@media (max-width:720px){.vlaws{grid-template-columns:1fr}}"
             ".vlaw{border:1px solid var(--line);border-radius:10px;"
             "background:#fff;overflow:hidden}"
             ".vlaw-h{padding:10px 13px;border-bottom:1px solid var(--line-2);"
             "display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}"
             ".vlaw-h b{font-size:14.5px}"
             ".vlaw-h .law{font-size:12px;color:var(--ink2);flex:1 1 auto;"
             "min-width:0}"
             ".vlaw--bad .vlaw-h{background:#fdf1f0}"
             ".vlaw--warn .vlaw-h{background:#fdf6ec}"
             ".vlaw--ok .vlaw-h{background:#f0f8f2}"
             ".vlaw ul{list-style:none;margin:0;padding:4px 13px 9px}"
             ".vlaw li{display:flex;gap:9px;align-items:flex-start;"
             "font-size:13px;padding:6px 0;border-bottom:1px dashed "
             "var(--line-2);line-height:1.5}"
             ".vlaw li:last-child{border-bottom:none}"
             ".vlaw .m{flex:none;width:15px;font-weight:700;text-align:center}"
             ".vlaw .m--ok{color:var(--good)}"
             ".vlaw .m--no{color:var(--critical)}"
             ".vlaw .m--w{color:var(--gold)}"
             ".vlaw .m--u{color:var(--muted)}"
             ".vlaw .rq{flex:1 1 auto;min-width:0}"
             ".vlaw .rq i{font-style:normal;color:var(--ink2);display:block;"
             "font-size:12px;margin-top:1px}"
             ".vlaw-f{padding:8px 13px;border-top:1px solid var(--line-2);"
             "background:var(--bg-2);font-size:11.5px;color:var(--muted);"
             "line-height:1.5}"
             ".csec h2{font-size:15px;text-transform:none;letter-spacing:0;font-weight:600;color:var(--ink)}"
             ".cfold{border-radius:16px;border-color:var(--line);box-shadow:0 1px 2px rgba(16,24,40,.05);background:#fff;transition:box-shadow .2s}"
             ".cfold:hover{box-shadow:0 6px 18px -8px rgba(16,24,40,.18)}"
             ".cfold > summary{gap:12px;padding:10px 12px 10px 12px!important}.cfold > summary::before{content:none!important}"
             ".cfold > summary:hover{background:none!important}"
             ".cfold-i{display:grid;place-items:center;flex:none;width:34px;height:34px;border-radius:50%;"
             "background:color-mix(in srgb,var(--tc) 14%,#fff);color:var(--tc);transition:transform .2s}"
             ".cfold-i svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}"
             ".cfold > summary:hover .cfold-i{transform:rotate(-10deg) scale(1.1)}"
             ".cfold[open] .cfold-i{background:var(--tc);color:#fff}"
             ".cfold-n{background:#F1F2F4;color:var(--ink2)!important;border-radius:999px;padding:3px 10px;font-size:11.5px!important;text-transform:none!important;letter-spacing:0!important}"
             ".cfold-x{display:grid;place-items:center;flex:none;width:32px;height:32px;border-radius:50%;border:1px solid var(--line);color:var(--muted)}"
             ".cfold-x svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round;transition:transform .2s}"
             ".cfold[open] .cfold-x svg{transform:rotate(180deg)}"
             ".cfold-b{padding:6px 16px 16px!important}"
             ".vcks{display:flex;flex-direction:column}"
             ".vck{display:flex;align-items:center;gap:12px;padding:11px 4px;border-top:1px solid var(--line-2)}.vck:first-child{border-top:0}"
             ".vck .si{flex:none;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;font-style:normal;font-weight:700;font-size:13px;color:var(--muted);background:#EEF1F5}"
             ".vck .si--ok{color:#1E7B46;background:#E7F4ED}.vck .si--bad{color:#A6192E;background:#F9E7E5}"
             ".cfold-n:has(.vown){background:none;padding:0}"
             ".vck-x{flex:1;min-width:0}.vck-l{font-weight:600;color:var(--ink)}"
             ".vck-d{font-size:12.5px;color:var(--muted);margin-top:1px}"
             # state map
             ".vmapw{display:grid;grid-template-columns:auto minmax(0,1fr);gap:16px;margin-top:9px;align-items:start}"
             "@media (max-width:980px){.vmapw{grid-template-columns:1fr}}"
             ".vmap{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 18px 12px}"
             ".vmap-g{display:grid;grid-template-columns:repeat(12,34px);grid-auto-rows:34px;gap:4px}"
             ".vmap-g b{display:grid;place-items:center;border-radius:8px;font-size:10.5px;font-weight:600;background:#EEF1F5;color:#9AA5B4;transition:transform .15s}"
             ".vmap-g b.law{background:#DCE6F2;color:#5B6678}"
             ".vmap-g b.ok{background:#BFE8CF;color:#166b45;cursor:pointer}"
             ".vmap-g b.warn{background:#F7DFA8;color:#7A4E00;cursor:pointer}"
             ".vmap-g b.bad{background:#F2B3BD;color:#8A1224;cursor:pointer}"
             ".vmap{position:relative}.vmap-us{position:absolute;right:18px;bottom:44px;border-radius:8px;padding:6px 12px;font-size:11px;font-weight:700;background:#BFE8CF;color:#166b45}"
             ".vmap-us.bad{background:#F2B3BD;color:#8A1224}.vmap-us.warn{background:#F7DFA8;color:#7A4E00}"
             ".vfixed .si{background:#E7F4ED;color:#1E7B46}"
             # the national rule failing rings every state
             ".vmap.us-bad .vmap-g b{box-shadow:inset 0 0 0 2px #E4768A}.vmap.us-warn .vmap-g b{box-shadow:inset 0 0 0 2px #E5B54B}"
             ".vmap-g b.soon{background:#fff;box-shadow:inset 0 0 0 1.5px #9AA5B4;border:0;color:#5B6678}"
             ".vmap-g b.ask{box-shadow:inset 0 0 0 2px var(--navy)}"
             ".vmap-g b[data-s]:hover{transform:scale(1.12)}"
             ".vmap-g b.on{outline:2px solid var(--navy);outline-offset:1px}"
             ".vmap-k{display:flex;flex-wrap:wrap;gap:6px 14px;margin-top:12px;font-size:11.5px;color:var(--muted)}"
             ".vmap-k span{display:inline-flex;align-items:center;gap:5px}.vmap-k i{width:10px;height:10px;border-radius:3px}"
             ".vmap-c{display:flex;flex-direction:column;gap:10px}.vmap-c .vlaw[data-st]:not(.on){display:none}"
             ".cfold > summary,.cfold-t{text-transform:none!important;letter-spacing:0!important;font-size:14px!important;font-weight:600!important;color:var(--ink)}"
             ".vown{font-size:11px;letter-spacing:0;text-transform:none;border-radius:999px;padding:3px 10px}"
             ".vi-t{font-size:15px;font-weight:600}"
             ".vi-w{color:var(--muted);margin-top:2px}"
             ".vi-dd .vi-s{margin:0 0 8px;color:var(--ink2)}"
             # header like the Categories title area
             # kiri 1/2: header like Pacing's Order Details: tab bar on top of one facts card
             ".ohd{margin:0 0 16px}.ohd .ctabs{border-radius:16px 16px 0 0;margin:0}"
             ".ocard{background:#fff;border-radius:0 0 16px 16px;box-shadow:var(--shadow);overflow:hidden}"
             ".ohd>.ocard:first-child{border-radius:16px}"
             ".otop .csibs{float:right;margin:2px 0 0 12px}"
             ".otop{padding:18px 22px 16px;background:linear-gradient(180deg,#F5F8FC,#fff)}"
             ".otop-n{font:400 26px/1.2 Jost,Poppins,sans-serif;color:var(--navy)}"
             ".otop-m{display:flex;flex-wrap:wrap;align-items:center;gap:4px 10px;margin-top:4px;font-size:13px;color:var(--muted)}"
             ".otop-m a{color:var(--blue);font-weight:500}.otop-m i{width:4px;height:4px;border-radius:50%;background:#C4CCD6}"
             ".ochk{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-top:1px solid var(--line-2)}"
             ".oc{display:flex;align-items:center;gap:12px;padding:14px 20px;border-left:1px solid var(--line-2);transition:background .15s}"
             ".oc:first-child{border-left:0}.oc:hover{background:#F8FAFD}"
             ".oc i{display:grid;place-items:center;flex:none;width:38px;height:38px;border-radius:50%;background:#EEF1F5;color:#7B8696;transition:transform .2s}"
             ".oc:hover i{transform:rotate(-10deg) scale(1.08)}"
             ".oc i svg{width:19px;height:19px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}"
             ".oc small{display:block;font-size:12px;color:var(--muted)}"
             ".oc b{display:block;font-size:17px;font-weight:600;color:var(--navy);line-height:1.25}"
             ".oc--bad i{background:#FBE4E7;color:#C0392B}.oc--bad b{color:#A6192E}"
             ".oc--ok i{background:#DDF3E6;color:#1E8A4C}.oc--ok b{color:#1E6B3F}"
             "@media (max-width:900px){.ochk{grid-template-columns:repeat(2,minmax(0,1fr))}.oc:nth-child(3){border-left:0}}"
             ".si--ok{color:#1E7B46;background:#E7F4ED}.si--bad{color:#A6192E;background:#F9E7E5}"
             "</style>")


def _steps(pairs):
    """A tick or a cross per step, on one line, with no pill anywhere."""
    out = []
    for row in pairs:
        label, ok = row[0], row[1]
        note = row[2] if len(row) > 2 else ""
        out.append(f"<span class='vstep vstep--{'y' if ok else 'n'}'>"
                   f"<i>{'&#10003;' if ok else '&#10005;'}</i>{e(label)}"
                   + (f"<span style='color:var(--muted)'>{e(note)}</span>"
                      if note else "") + "</span>")
    return "".join(out)


def _listy(items):
    """a, b and c — for a sentence, not a bullet list."""
    xs = [x for x in items if x]
    if not xs:
        return ""
    if len(xs) == 1:
        return xs[0]
    return ", ".join(xs[:-1]) + " and " + xs[-1]


# The launcher's cheers glasses (MARTINI in its index.html), for a fix that went live.
GFIX_JS = ("<script>addEventListener('DOMContentLoaded',function(){var c=document.getElementById('gchk'),K='gtmfix',P=window.parent;"
    "var GL='MART',BANG='<b>!</b>';"
    "function say(t,sub,bad,undo){var n=document.querySelector('.gsay');if(!n){n=document.createElement('div');"
    "var v=document.querySelector('.vissues');v?v.before(n):document.querySelector('.wrap').prepend(n);}"
    "n.className='gsay'+(bad?' bad':'');n.innerHTML='<i class=\\'gsi'+(bad?'':' go')+'\\'>'+(bad?BANG:GL)+'</i><div><b></b><span></span></div>'"
    "+(undo?'<button type=\\'button\\' class=\\'ghost gun\\'>Undo</button>':'');"
    "n.querySelector('b').textContent=t;n.querySelector('span').textContent=sub||'';"
    "if(undo)n.querySelector('.gun').onclick=function(){this.disabled=true;this.textContent='Undoing\\u2026';"
    "ask({type:'scanner:gtmrollback',container:undo.c,version:undo.p},function(r){"
    "r.errors?say('Undo failed',r.errors[0],1):say('Old version is back','The GTM fix is off.',1)})};}"
    "function ask(m,cb){addEventListener('message',function h(e){if(e.data&&e.data.type===m.type){"
    "removeEventListener('message',h);cb(e.data.result||{});}});P.postMessage(m,'*');}"
    "var s;try{s=JSON.parse(localStorage.getItem(K)||'null')}catch(_){}"
    "if(s&&c&&s.u===c.dataset.u&&s.at!==c.dataset.at){localStorage.removeItem(K);"
    "var now=JSON.parse(c.dataset.v),gone=s.v.filter(function(x){return now.indexOf(x)<0});"
    "if(!gone.length)say('GTM fix is live',s.v.length?'Still firing: '+s.v.join(', '):'',0,s);"
    "else{say('Tracking stopped for '+gone.join(', '),'Putting the old version back\\u2026',1);"
    "ask({type:'scanner:gtmrollback',container:s.c,version:s.p},function(r){"
    "r.errors?say('Put back failed',r.errors[0],1):say('Old version is back','Tracking stopped for '+gone.join(', ')+'.',1)})}}"
    "document.querySelectorAll('.gfx').forEach(function(b){if(P===window){b.remove();return;}"
    "ask({type:'scanner:gtmlive',container:b.dataset.c},function(r){if(!r.live)return;"
    "var v=document.querySelector('.vissues'),g=[].slice.call(document.querySelectorAll('.vi--g'));b.remove();"
    "var f=document.createElement('details');f.className='vfixed';"
    "f.innerHTML='<summary><i class=\\'si si--ok\\'>\\u2713</i>Fixed in GTM<span>'+g.length+'</span></summary><div class=\\'vissues\\'></div>';"
    "g.forEach(function(x){f.querySelector('.vissues').appendChild(x)});v.after(f);"
    "if(!v.children.length)v.remove();});"
    "b.onclick=function(ev){ev.stopPropagation();b.disabled=true;b.textContent='Publishing\\u2026';"
    "ask({type:'scanner:gtmfix',container:b.dataset.c,has_banner:b.dataset.b==='1'},function(r){"
    "if(r.errors){b.disabled=false;b.textContent='Fix in GTM';say('GTM fix didn\\'t publish',r.errors[0],1);return;}"
    "if(r.already){b.textContent='Already set';return;}"
    "if(r.rolled_back){b.textContent='Put back';say('Old version is back','Pixels went missing after publishing.',1);return;}"
    "b.textContent='Live';localStorage.setItem(K,JSON.stringify({u:c.dataset.u,at:c.dataset.at,v:JSON.parse(c.dataset.v),c:b.dataset.c,p:r.previous}));"
    "var x=document.querySelector('.xnote'),go=x&&x.closest('.card').querySelector('button');"
    "if(go&&go.offsetParent){say('Live, checking tracking','Re-scanning\\u2026');go.click();return;}"
    "fetch(location.pathname.replace(/\\/consent.*$/,'')+'/rerun',{method:'POST'}).then(function(x){location.href=x.url;})"
    "})}})});</script>").replace("MART", "<svg viewBox=\\'0 0 24 24\\' width=\\'20\\' height=\\'20\\' fill=\\'none\\' stroke=\\'currentColor\\' stroke-width=\\'1.5\\' stroke-linecap=\\'round\\' stroke-linejoin=\\'round\\'><g class=\\'clkl\\'><path d=\\'M4.2 7.5l5.2-1.4 .9 4.6a2.8 2.8 0 0 1-5.3 1.4z\\'/><path d=\\'M8.1 13.6l1.3 5\\'/><path d=\\'M7.4 19.1l3.6-1\\'/><path d=\\'M5.2 10.2l4.6-1.2\\' stroke-width=\\'1.1\\'/></g><g class=\\'clkr\\'><path d=\\'M19.8 7.5l-5.2-1.4-.9 4.6a2.8 2.8 0 0 0 5.3 1.4z\\'/><path d=\\'M15.9 13.6l-1.3 5\\'/><path d=\\'M16.6 19.1l-3.6-1\\'/><path d=\\'M18.8 10.2l-4.6-1.2\\' stroke-width=\\'1.1\\'/></g><g class=\\'clks\\' stroke-width=\\'1.3\\'><path d=\\'M12 1.5v2.3\\'/><path d=\\'M8.6 2.6l1 1.6\\'/><path d=\\'M15.4 2.6l-1 1.6\\'/></g></svg>")


def _amap(public_id):
    """The Account Map's GTM account for a container, or ''."""
    try:
        from engine.collectors.analytics import account_map
        return account_map(str(public_id or "").upper())
    except Exception:  # noqa: BLE001
        return ""


_CHECK_ICON = {
    "Banner tool": _FOLD_ICON["Cookie banner"][0],
    "Banner shows up": "M3 5h18v14H3zM3 15h18M7 17.5h4",
    "Tracking before OK": _FOLD_ICON["Tracking before they say OK"][0],
    "Tracking after No": _FOLD_ICON["Tracking after they say no"][0],
}


def _tile(value, label, tip="", edge=None):
    """One of the four checks: a status-colored icon circle, the label, the answer. Hover is the definition."""
    kind = {"var(--good)": "ok", "var(--critical)": "bad"}.get(edge, "na")
    import re
    m = re.search(r'data-tip="([^"]*)"', tip or "")
    ic = _CHECK_ICON.get(label, "M12 12h.01")
    return (f"<div class='oc oc--{kind}'" + (f" data-tip=\"{m.group(1)}\"" if m else "") + ">"
            f"<i><svg viewBox='0 0 24 24'><path d='{ic}'/></svg></i>"
            f"<div><small>{label}</small><b>{value}</b></div></div>")


def _conv_urls(audit):
    """The conversion URLs off the audit's stored options."""
    import json
    try:
        return (json.loads(audit.get("options") or "{}")
                or {}).get("conversion_urls") or []
    except Exception:  # noqa: BLE001
        return []


EXT_MIN = "1.9.2"   # first version that works inside the launcher's Site Scanner tab


def ext_steps():
    """Install steps, same as the launcher's (one extension for both)."""
    return (
        "<div class='xinst'><b>Install Site Scanner</b> to scan from your browser"
        "<ol><li><a href='/extension.zip' download='site-scanner.zip'>Download site-scanner.zip</a> and unzip it</li>"
        "<li>Open <button type='button' class='xcopy' data-tip='Copies it. Paste it in a new tab' "
        "onclick=\"navigator.clipboard.writeText('chrome://extensions');this.textContent='copied'\">"
        "chrome://extensions</button> in a new tab, turn on Developer mode</li>"
        "<li>Remove the old Site Scanner if you have one, then Load unpacked and pick the unzipped folder</li>"
        f"<li>Reload this page. You should see version {e(_ext_version())}</li></ol></div>")


EXT_CSS = (
    "<style>.xinst{margin-top:12px;padding:12px 16px;border-radius:12px;background:#f5f8fd;font-size:13.5px;color:var(--ink2)}"
    ".xinst ol{margin:6px 0 0 18px;line-height:1.85}"
    ".xcopy{font:inherit;font-size:12.5px;padding:1px 8px;border-radius:6px;border:1px solid var(--line);background:#fff;cursor:pointer}"
    ".xnote{font-size:12.5px;color:var(--muted);margin:10px 0 0}"
    ".vici-log{display:none!important}"
    ".xbar{margin-top:12px;display:flex;align-items:center;gap:12px;font-size:13px;color:var(--ink2)}"
    ".xbar-t{flex:1;max-width:420px;height:8px;border-radius:999px;background:var(--soft,#E0EDF6);overflow:hidden}"
    ".xbar-t i{display:block;height:100%;width:6%;border-radius:999px;background:linear-gradient(90deg,#0066B3,#4D9AE8);transition:width .6s}"
    "</style>")


def ext_show_js(el_id, go_id, man_id):
    """Button when the extension is here, install steps when it isn't."""
    return (f"<script>(function(){{var el=document.getElementById('{el_id}'),"
            f"go=document.getElementById('{go_id}'),man=document.getElementById('{man_id}');"
            f"go.style.display='none';setTimeout(function(){{"
            f"if(el.dataset.extension==='present'){{go.style.display='inline-flex';man.style.display='none';}}"
            f"}},400);"
            # The extension prints a text log into .vici-log. Show a bar instead.
            f"new MutationObserver(function(){{var lg=el.querySelector('.vici-log');if(!lg)return;"
            f"var b=el.querySelector('.xbar');if(!b){{b=document.createElement('div');b.className='xbar';"
            f"b.innerHTML='<div class=\"xbar-t\"><i></i></div><span></span>';lg.before(b);}}"
            f"var t=lg.textContent,m=t.match(/\\((\\d+)%\\)/),done=/finished/.test(t);"
            f"var pc=done?100:(m?Math.max(+m[1],6):6),tx=done?'Done, reloading\u2026':pc+'%';"
            f"if(b.dataset.t===tx)return;b.dataset.t=tx;b.querySelector('i').style.width=pc+'%';"
            f"b.querySelector('span').textContent=tx;go.textContent=done?'Done':'Scanning\u2026';}})"
            f".observe(el,{{childList:true,subtree:true,characterData:true}});"
            f"}})();</script>")


def _capture_panel(aid, url, why, heading="This scan ran without a browser",
                   extra_urls=()):
    """
    The handoff to the extension, on the page where it is needed.

    WHY IT BELONGS HERE.

    A basic scan is what happens when bot protection turns Playwright away, and
    the honest label for the four sections it costs us is "not tested". That
    label was the end of the page: correct, complete, and no way forward. The
    extension has been able to answer all four for builds — from the operator's
    own Chrome, on their own IP, which challenge pages let through because it
    is a person — and nothing on the page that explains what is missing said so.
    A graceful degradation needs something loud somewhere else, or it is just a
    silent failure with good manners.

    ONE BUTTON, NO COPYING. The content script finds #vici-consent, reads the
    id and the target off it and wires the button straight to the worker, the
    same way the blocked-crawl panel works. The manual instructions stay for
    the browser that does not have the extension, because a hidden button and
    a missing extension look identical from here.
    """
    return (
        f"<div class='card' id='vici-consent' data-audit-id='{e(aid)}' "
        f"data-target='{e(url)}' "
        # THE CONVERSION URLS TRAVEL WITH THE BUTTON.
        #
        # They are on the audit and the extension has no business knowing
        # which pages a client counts as conversions — but it has to scan
        # them, because that is where conversion pixels fire. A capture that
        # did the homepage alone came back reporting every bought product as
        # never firing.
        f"data-urls='{e(' '.join(extra_urls or []))}' "
        f"style='margin-top:16px'>"
        f"<b style='font-size:15px'>{e(heading)}</b>"
        f"<p class='sm' style='color:var(--ink2);margin:5px 0 0'>{why}</p>"
        f"<p style='margin:12px 0 0'><button id='vici-consent-go' "
        f"class='btn' type='button'>Scan in my browser</button></p>"
        f"<div id='vici-consent-manual'>{ext_steps()}</div>"
        f"<p class='xnote'>About a minute. This page reloads when it's done.</p>"
        f"</div>" + EXT_CSS + ext_show_js('vici-consent', 'vici-consent-go', 'vici-consent-manual'))


def consent_html(audit: dict, detail: dict | None, tabs: str = "") -> str:
    """Render the consent detail page for one audit."""
    aid = audit.get("id") or ""
    client = audit.get("client_name") or "—"
    url = audit.get("target_url") or ""
    crumbs = [("Audits", "/"), (client, f"/audits/{aid}"),
              ("Consent scan", None)]

    if not detail or not (detail.get("scan") or {}):
        # AN EMPTY PAGE WITH A WAY FORWARD.
        #
        # "Re-run with Consent ticked" is the right advice exactly once: when
        # the phase was never asked for. On a site that turns the server away
        # it is advice to do the thing that already failed, and it was the only
        # thing here.
        body = (
            "<div class='card'><b>No consent detail was stored for this run."
            "</b><div class='sm' style='color:var(--ink2);margin-top:8px;"
            "line-height:1.65'>"
            "Either the consent scan was not ticked, or this audit predates "
            "the build that started keeping the full scan. Re-run with "
            "<b>Consent &amp; privacy</b> ticked and the detail will be here."
            "</div></div>"
            + _capture_panel(
                aid, url,
                "Blocked sites still scan fine from your own Chrome.",
                heading="Or scan it from your browser",
                extra_urls=_conv_urls(audit)))
        return _shell(f"Consent — {client}", _PAGE_CSS + tabs + body,
                      heading="Consent scan", crumbs=crumbs,
                  sub="Who fires before the cookie banner? We name names.")

    scan = detail.get("scan") or {}
    pages = detail.get("pages") or []
    want = detail.get("requested") or {}
    mode = scan.get("mode") or "unknown"
    basic = mode != "full"

    # ---------------------------------------------------------------- header
    src = scan.get("source") or ""
    scanned = scan.get("scanned_at")
    head = []
    if basic:
        # A BASIC SCAN CANNOT PASS WHAT IT NEVER SAW, and the empty tables
        # below look exactly like clean ones.
        head.append(
            "<div class='sm' style='color:#8a5d05;background:#fdf6ec;"
            "border-left:3px solid var(--gold);border-radius:8px;"
            "padding:8px 11px;margin-top:9px;line-height:1.5'>"
            "Ran without a browser. Empty lists below mean untested, "
            "not clean.</div>")
    _npg = len(pages) or 1
    _meta = [f"<a href='{e(url)}' target='_blank' rel='noopener'>{e(url.split('//')[-1].rstrip('/'))}</a>",
             f"Scanned {e(scanned) if scanned else _fmt_when(audit.get('completed_at'))}",
             f"{_npg} page{'' if _npg == 1 else 's'}"]
    if src == "extension":
        _meta.append("from your Chrome")
    elif basic:
        _meta.append("no browser")
    _top = (f"<div class='otop'><div class='otop-n'>{e(client)}</div>"
            f"<div class='otop-m'>{' <i></i> '.join(_meta)}</div></div>")

    # ------------------------------------------------------- the four answers
    #
    # THE PAGE OPENED WITH A WALL OF TABLES.
    #
    # Everything on it was evidence and none of it was a summary, so the first
    # thing anybody did was scroll looking for the four things the scan exists
    # to answer. They are the four things, so they go first — and each one says
    # UNTESTED where it was untested, because a tile reading "0" and a tile
    # reading "not tested" mean opposite things and looked the same.
    _cmps = scan.get("cmps") or []
    _no_cmp = not _cmps
    # THE TILE MUST COUNT THE ROWS THE TABLE PRINTS.
    #
    # This added the scan-level list to every page's list and got three where
    # the table below showed one, because the table shows one OR the other:
    # the per-page list when there is one, the merged list when there is not.
    # A headline number that disagrees with the rows under it is worse than no
    # headline number, so both now come from the same list, built once.
    _pre_all = list(scan.get("pre_consent") or [])
    _tagged = []
    for pg in pages:
        _tagged += list(_tag((pg.get("scan") or {}).get("pre_consent") or [],
                             pg.get("url")))
    if _tagged:
        _pre_all = _tagged
    _pre_real = [t for t in _pre_all
                 if str(t.get("severity") or "").lower() not in ("info",
                                                                 "informational")]
    _rej = scan.get("post_reject") or []
    _RED, _GREEN = "var(--critical)", "var(--good)"

    # An untested tile gets a GREY edge, never the default blue. The accent bar
    # is the only part of a tile you read from across the room, and blue is the
    # color every other tile on this dashboard uses for "here is a number".
    _GREY = "var(--line-2)"

    def _untested():
        return "Not tested"

    tiles = [
        _tile(e(", ".join(c.get("name") or "?" for c in _cmps)[:34])
              if _cmps else "None",
              "Banner tool", _t("cmp"),
              _GREEN if _cmps else _RED),
        _tile("Yes" if scan.get("banner_visible") is True else
              ("No" if scan.get("banner_visible") is False else _untested()),
              "Banner shows up",
              _t("banner"),
              _GREEN if scan.get("banner_visible") is True else
              (_RED if scan.get("banner_visible") is False else _GREY)),
        _tile(_untested() if basic else e(len(_pre_real)),
              "Tracking before OK", _t("pre_consent"),
              _GREY if basic else (_RED if _pre_real else _GREEN)),
        # NO BANNER IS NOT "NOT TESTED".
        #
        # On a site with no CMP there is no Reject button, and there never
        # will be one — "not tested" reads as a gap somebody could go and
        # close, which is how the re-run panel ended up being offered on a
        # scan that had nothing left to find. Name the reason instead.
        _tile(e(len(_rej)) if scan.get("reject_tested")
              else ("No button" if _no_cmp else _untested()),
              "Tracking after No", _t("reject"),
              (_RED if _rej else _GREEN) if scan.get("reject_tested")
              else _GREY),
    ]
    _bar, _sib = (tabs.split("<details class='csibs'>", 1) + [""])[:2]
    if _sib:
        _top = _top.replace("<div class='otop'>", "<div class='otop'><details class='csibs'>" + _sib, 1)
    parts = [_PAGE_CSS, f"<div class='ohd'>{_bar}<div class='ocard'>{_top}<div class='ochk'>{''.join(tiles)}</div></div></div>"
             , "".join(head)]

    # ONLY OFFER A RE-RUN THAT COULD CHANGE THE ANSWER.
    #
    # This shipped offering the capture whenever Reject was untested — and on
    # a site with NO consent banner at all, Reject can never be tested, by any
    # browser, ever. So a run that worked perfectly, from the operator's own
    # Chrome, still ended with a gold panel telling them to run it again, and
    # running it again produced the identical page. That is worse than a
    # missing button: it is a button that pretends there is more to get.
    #
    # "No Reject control on a site with no CMP" is a FINDING. It belongs in
    # the Reject section, which already says it, not in a panel headed "some
    # of this was never tested".
    _reject_gap = (not scan.get("reject_tested")) and not _no_cmp
    _gpc_gap = not scan.get("gpc_tested")
    if basic or _reject_gap or _gpc_gap:
        _gaps = []
        if basic:
            # No "and" inside a list item — _listy adds its own, and two in
            # one sentence made the list unreadable.
            _gaps.append("the banner, Consent Mode, everything that fired "
                         "before consent")
        if _reject_gap:
            _gaps.append("what fires after Reject")
        if _gpc_gap:
            _gaps.append("what fires despite Global Privacy Control")
        # Bot protection turning the server away looks exactly like this.
        _why = ("Finish the scan from your Chrome." if basic
                else "Not tested: " + _listy(_gaps) + ".")
        parts.append(_capture_panel(
            aid, url, _why,
            heading=("This site blocks our scanner" if basic
                     else "Some checks didn't run"),
            extra_urls=want.get("conversion_urls") or []))

    # ------------------------------------------------- what is wrong, and whose
    #
    # THE ONE BLOCK FOR SOMEBODY WHO KNOWS NOTHING ABOUT ANY OF THIS.
    #
    # This page is written for a reader who does not know what a container is,
    # has never heard of Consent Mode, and needs to leave knowing three
    # things: what is wrong, what has to happen, and who does it. Everything
    # else on the page is the evidence behind those three, and evidence is
    # what you open when you doubt a conclusion — not what you wade through on
    # the way to one. So this is first, it is in plain sentences, and every
    # technical fact behind it is one disclosure triangle away.
    #
    # THE FIX AND THE OWNER TRAVEL TOGETHER. "A pixel fires pre-consent" is
    # our work queue in a container we own and a conversation in the client's,
    # and the badge is what tells those apart before anybody starts typing.
    # The facts read here are established further down the page — hoisted, not
    # duplicated, so there is still one definition of each.
    gtm = scan.get("gtm") or {}
    bought = {str(x) for x in (want.get("products") or [])}
    _impl = str(want.get("implementation") or "").lower()
    _ours = ("vici" in _impl or _impl == "gtm"
             or any(_amap(i) for i in ((scan.get("gtm") or {}).get("container_ids") or [])))
    VICI = "<span class='vown vown--vici'>Vici</span>"
    CLIENT = "<span class='vown vown--client'>Client</span>"
    _owner = VICI if _ours else CLIENT
    _issues = []
    # FIX IN GTM (kiri 1/2): the launcher publishes Consent Mode defaults + holds ad pixels in a container on the
    # Account Map. Only shown inside the launcher, which holds the GTM login.
    _gfix = next((i for i in ((scan.get("gtm") or {}).get("container_ids") or []) if _amap(i)), "")
    _fixbtn = [(f"<button class='btn gfx' type='button' data-c='{e(_gfix)}' data-b='{0 if _no_cmp else 1}'>"
               f"Fix in GTM</button>") if _gfix else ""]  # one button: one publish fixes every row it is on

    def _issue(kind, title, plain, fix, owner, detail="", act="", g=False):
        """
        One problem, in four parts a non-specialist can act on.

        `title`   what is wrong, as a sentence, no jargon
        `plain`   why it matters, in the terms a business owner thinks in
        `fix`     the thing that has to happen
        `owner`   who does it
        `detail`  the technical evidence, folded away
        """
        _issues.append(
            f"<div class='vi vi--{kind}{' vi--g' if g else ''}'><div class='vi-h'>{owner}"
            f"<div class='vi-x'>"
            f"<div class='vi-t'>{title}</div>"
            f"<div class='vi-w'>{fix}</div>{act}</div></div>"
            f"<details class='vi-d'><summary data-tip='More' aria-label='More'>"
            f"<svg viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' "
            f"stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'>"
            f"<path d='M6 9l6 6 6-6'/></svg></summary>"
            f"<div class='vi-dd'><div class='vi-s'>{plain}</div>"
            + (f"<div class='vi-ev'>{detail}</div>" if detail else "")
            + "</div></details></div>")

    # Ordered by dependency, because that is the order the work has to happen
    # in: a mechanism has to exist before anything can be gated on it, and
    # gating has to exist before Consent Mode means anything.
    _mech_fail = [c for c in (scan.get("state_checks") or [])
                  if str(c.get("check")) == "Opt-out mechanism"
                  and str(c.get("status", "")).lower() == "fail"]
    if _mech_fail and not basic:
        _sts = sorted({str(c.get("state")) for c in _mech_fail})
        _issue("bad",
               "Visitors have no way to opt out of tracking",
               f"Residents of {e(', '.join(_sts))} have a legal right to tell "
               f"this site to stop selling or sharing their data. There is "
               f"nothing on the site that lets them.",
               "Install a consent banner (a CMP). One install delivers the "
               "opt-out link, the browser opt-out signal and the ability to "
               "hold tags back until someone chooses. The law asks for the "
               "opt-out, not the banner — the banner is just the cheapest way "
               "to deliver all of it at once."
               + (" Once it is in, Vici wires the tags to it." if _ours else ""),
               CLIENT,
               "No CMP signature matched, no opt-out link text was found on "
               "the page, and " + ("the GPC signal was ignored"
                                   if scan.get("gpc_fires") else
                                   "this state has no universal-signal rule "
                                   "to fall back on") + ".")
    # EVERY FAILING STATE REQUIREMENT GETS A LINE OF ITS OWN.
    #
    # California asks for three separate things and the page reported one, so
    # a site missing all three read as a site missing the famous one. Each is
    # a different section of the statute with a different fix, and lumping
    # them loses which is which.
    # NAME THE STATE, DO NOT SAY "CERTAIN STATES".
    #
    # "Certain states require a clearly labeled link" makes the reader ask
    # which — and the answer is sitting three words away in the same object.
    # The states go in as a pill, colored, where the eye lands first, and the
    # sentence that used to append "Applies here because this client targets
    # CA" comes out, because that is the pill saying itself again.
    #
    # And "The scan could not find one" comes out of every row. The heading
    # already says there is no link; a scan reporting an absence it did not
    # observe is not a thing that happens here.
    def _sp(states):
        return "".join(f"<span class='vstate'>{e(x)}</span>" for x in states)

    def _subj(states, verb):
        """
        The pills, then a verb that agrees with how many of them there are.

        "CA CO TX requires a clearly labeled link" is the sentence this
        produced before the pills went in, and it is the kind of thing a
        client notices in a document about their legal exposure. The verbs
        are stored singular and bent here, because the caller does not know
        how many states will end up on the row.
        """
        one = len(states) == 1
        if not one:
            verb = {"requires": "require", "gives": "give", "flips": "flip",
                    "expects": "expect", "treats": "treat"}.get(verb, verb)
        return _sp(states) + " " + verb

    _law_titles = {
        "Opt-out link": ("There is no \u201cDo Not Sell or Share\u201d link",
                         "requires", "a clearly labeled link letting visitors "
                         "refuse the sale or sharing of their data.",
                         "Add a footer link reading \u201cYour Privacy "
                         "Choices\u201d or \u201cDo Not Sell or Share My "
                         "Personal Information\u201d that opens a working "
                         "opt-out. A CMP normally provides it."),
        "Sensitive info link": ("There is no sensitive-information link",
                                "gives", "visitors a SEPARATE right from the "
                                "opt-out above, needing its own link. It "
                                "covers precise location, health, race or "
                                "ethnicity and message contents.",
                                "Add a \u201cLimit the Use of My Sensitive "
                                "Personal Information\u201d link, or a "
                                "combined \u201cYour Privacy Choices\u201d "
                                "page that offers both rights."),
        "Notice at collection": ("There is no notice at the point of "
                                 "collection",
                                 "requires", "the categories of data collected "
                                 "and what they are used for to be disclosed "
                                 "where the collecting happens \u2014 a "
                                 "privacy policy in the footer is not by "
                                 "itself that notice.",
                                 "Add a short notice at collection (often a "
                                 "line plus a link inside the banner and on "
                                 "forms) listing the categories collected and "
                                 "the purposes."),
        "GPC signal": ("The browser's opt-out signal is being ignored",
                       "treats", "ignoring the automatic \u201cdo not sell my "
                       "data\u201d signal some browsers send as the same "
                       "thing as ignoring somebody who clicked opt out.",
                       "Configure the CMP to read Global Privacy Control and "
                       "suppress advertising tags when it is present."),
        "Under-16 opt-in": ("Under-16 visitors need to opt IN, not opt out",
                            "flips", "the rule for a visitor known to be under "
                            "16: their data cannot be sold or shared unless "
                            "they say yes first \u2014 the visitor at "
                            "13\u201315, a parent under 13.",
                            "If this audience includes families or minors, "
                            "the banner has to default to REJECT rather than "
                            "accept, and any age signal the site collects "
                            "needs a human review."),
        "Privacy policy link": ("There is no privacy policy link",
                                "expects", "every site that tracks visitors to "
                                "have an accessible privacy policy.",
                                "Publish a privacy policy and link it in the "
                                "footer of every page."),
    }
    _seen_law = set()
    # Failures before warnings. A "check whether your audience includes
    # minors" note printed above three outright missing links reads as the
    # most urgent thing on the page, and it is not.
    _law_order = {"fail": 0, "unknown": 1, "warn": 2}
    # WITHIN A SEVERITY, THE ORDER IS THE STATUTE'S, NOT THE ALPHABET'S.
    # Sorting the failures by name put "Notice at collection" above "Do Not
    # Sell or Share", which is the one everybody has heard of and the one a
    # CMP install fixes first.
    _law_rank = {"Privacy policy link": 0, "Opt-out link": 1,
                 "Sensitive info link": 2, "Notice at collection": 3,
                 "GPC signal": 4, "Under-16 opt-in": 5}
    for c in sorted((scan.get("state_checks") or []),
                    key=lambda x: (_law_order.get(
                        str(x.get("status") or "").lower(), 3),
                        _law_rank.get(str(x.get("check") or ""), 9),
                        str(x.get("check") or ""))):
        _ck = str(c.get("check") or "")
        _stt = str(c.get("status") or "").lower()
        if _ck == "Opt-out mechanism" or _stt in ("pass", "ok", "met"):
            continue
        if _ck not in _law_titles or _ck in _seen_law:
            continue
        _seen_law.add(_ck)
        _states_for = sorted({str(x.get("state")) for x in
                              (scan.get("state_checks") or [])
                              if str(x.get("check")) == _ck
                              and str(x.get("status") or "").lower()
                              not in ("pass", "ok", "met")})
        _ttl, _vb, _pl, _fx = _law_titles[_ck]
        # The pill IS the subject of the sentence: "CA requires a clearly
        # labeled link…". Nothing has to be appended to explain why the row
        # is on the page.
        _issue("warn" if _stt in ("warn", "unknown") else "bad", _ttl,
               _subj(_states_for, _vb) + " " + _pl,
               _fx, CLIENT,
               "<br>".join(e(str(x.get("detail") or "")) for x in
                           (scan.get("state_checks") or [])
                           if str(x.get("check")) == _ck
                           and str(x.get("status") or "").lower()
                           not in ("pass", "ok", "met")))
    # THE OBSERVED FACT, not only the statute row.
    #
    # Trackers contacted on a GPC page load is something the scan WATCHED
    # happen. The per-state rows say which states care; this says it occurred.
    # Reading it only off the state rows meant a scan whose states were never
    # recorded watched the signal being ignored and said nothing.
    if (scan.get("gpc_tested") and scan.get("gpc_fires")
            and "GPC signal" not in _seen_law):
        _gv = sorted({str(f.get("vendor")) for f in scan["gpc_fires"]})
        _issue("bad",
               "The browser's opt-out signal is being ignored",
               f"Some browsers send an automatic \u201cdo not sell my "
               f"data\u201d signal on every page. {e(_listy(_gv))} "
               f"{'were' if len(_gv) != 1 else 'was'} contacted anyway. "
               f"Several states treat that the same as ignoring somebody who "
               f"clicked opt out.",
               "Configure the consent platform to read Global Privacy Control "
               "and hold advertising tags back when it is present.",
               CLIENT,
               _trackers(scan["gpc_fires"][:10]))
        _seen_law.add("GPC signal")
    if _no_cmp and _pre_real and not basic:
        _vend = sorted({str(h.get("vendor")) for h in _pre_real})
        _issue("bad",
               f"{len(_vend)} tracking tag{'s' if len(_vend) != 1 else ''} "
               f"fire{'' if len(_vend) != 1 else 's'} before anyone agrees",
               f"{e(_listy(_vend))} "
               f"{'start' if len(_vend) != 1 else 'starts'} collecting the "
               f"moment a page loads, and there is no way for a visitor to "
               f"decline first. This is the pattern state regulators have "
               f"actually brought cases about.",
               ("Block these tags when the visitor's browser opts out. They "
                "keep firing for everyone else until a banner is added."
                if _gfix else
                "Hold these tags behind the consent banner so they only fire "
                "after someone accepts.")
               + ("" if _ours else " Vici supplies the exact procedure; the "
                                   "client's team applies it in their "
                                   "container."),
               _owner,
               _trackers(_pre_real[:12], page_col=any(
                   t.get("_page") for t in _pre_real)), _fixbtn.pop() if _fixbtn else "", g=bool(_gfix))
    _gt_out = list((gtm or {}).get("gtag_outside") or [])
    if _gt_out:
        _n = len(_gt_out)
        _issue("bad",
               f"{e(', '.join(_gt_out))} will stop firing",
               f"{'This tag is' if _n == 1 else 'These tags are'} set up twice: "
               f"a Tag Manager container is on the site, and the same "
               f"{'tag is' if _n == 1 else 'tags are'} also switched on by a "
               f"line of code sitting in the site's own pages. Google is "
               f"ending support for that combination, and when the change "
               f"reaches this container "
               f"{'the tag stops' if _n == 1 else 'those tags stop'} "
               f"collecting.",
               "Remove the hardcoded gtag('config', …) line from the page "
               "template or CMS and set the tag up inside the container "
               "instead. Check every template and plugin, not just the "
               "homepage."
               + (" Vici does the container half." if _ours else ""),
               CLIENT,
               "<div class='vurl'>Found in the page source: "
               + e(", ".join(_gt_out))
               + ((" &middot; already configured inside the container: "
                   + e(", ".join((gtm or {}).get("gtag_inside") or [])))
                  if (gtm or {}).get("gtag_inside") else "")
               + "</div>")
    if scan.get("consent_mode_default") is False and (gtm or {}).get("found"):
        _issue("warn",
               "Google tags are not told to wait",
               "Google Consent Mode is the switch that tells Google's tags to "
               "run in a limited, cookieless way until someone chooses. It is "
               "not set here, so Google tags run at full capability from the "
               "first page load and the banner has nothing to flip.",
               ("Add Consent Mode defaults to the container." if _no_cmp else
                "Declare Consent Mode defaults as denied in the container, "
                "then let the banner grant them."),
               _owner,
               "No <code>gtag('consent','default',...)</code> call was seen "
               "in the dataLayer before the first tag fired.", _fixbtn.pop() if _fixbtn else "", g=bool(_gfix))
    _miss = [p.get("product") for p in (scan.get("products") or [])
             if not int(p.get("fired") or 0)]
    _miss += sorted(bought - {p.get("product") for p in (scan.get("products") or [])})
    _miss = sorted(set(x for x in _miss if x))
    if _miss and not basic:
        _issue("warn",
               f"{e(_listy(_miss))} "
               f"{'products are' if len(_miss) != 1 else 'product is'} "
               f"running but not firing",
               "The campaign is live on the account and its tracking pixel "
               "was not seen on any page the scan visited, so it is running "
               "without the data it is supposed to collect.",
               "Install or repair the pixel, then re-run this scan to "
               "confirm it fires.",
               _owner,
               "Checked every page in the scan for each product's known "
               "pixel signatures; none matched.")
    # Safety net 2: after a Fix in GTM, the next scan of this site is compared with the one before it.
    _fired = sorted({str(h.get("vendor") if isinstance(h, dict) else h)
                     for h in (scan.get("pre_consent") or []) + (scan.get("post_consent") or [])})
    if _gfix:
        parts.append(f"<i id='gchk' hidden data-u='{e(url)}' data-at='{e(scan.get('scanned_at') or '')}' "
                     f"data-v='{e(json.dumps(_fired))}'></i>" + GFIX_JS)
    if _issues:
        parts.append(_sec(
            "What needs fixing",
            f"<div class='vissues'>{''.join(_issues)}</div>"
            # kiri 1/2: anywhere on a row opens it, not just the arrow
            "<script>document.querySelectorAll('.vi').forEach(function(r){r.onclick=function(ev){"
            "if(ev.target.closest('button,a,summary,.vi-dd'))return;var d=r.querySelector('.vi-d');"
            "if(d)d.open=!d.open;}})</script>"))
    else:
        parts.append(_sec(
            "What needs fixing",
            "<div class='vi-none'><b>Nothing to fix.</b></div>"))

    # ------------------------------------------------------- CMP + container
    parts.append("<div class='csec'><h2>The details</h2></div>")
    cmp_rows = []
    for c in (scan.get("cmps") or []):
        ev = c.get("evidence") or []
        cmp_rows.append([
            f"<b>{e(c.get('name') or '?')}</b>"
            + (f"<div class='sm' style='color:var(--muted)'>{e(c['notes'])}</div>"
               if c.get("notes") else ""),
            e(c.get("gtm_event") or "—"),
            "".join(f"<div><code style='font-size:11.5px;word-break:break-all'>"
                    f"{e(str(x)[:150])}</code></div>" for x in ev[:6])
            + (f"<div class='sm' style='color:var(--muted)'>"
               f"and {len(ev) - 6} more</div>" if len(ev) > 6 else "")])
    if cmp_rows:
        parts.append(_sec(
            "Cookie banner", _rows([f"CMP{_t('cmp')}",
                                       f"GTM event{_t('gtm_event')}",
                                       "Matched on"], cmp_rows,
                                      ["26%", "26%", "48%"]),
            "The evidence column is what it matched on, so a wrong "
            "identification is checkable rather than taken on trust.",
            tip="cmp", fold=True,
            count=e(", ".join(c.get("name") or "?" for c in _cmps))))
    else:
        parts.append(_sec(
            "Cookie banner",
            "<div class='card'><b>No recognized consent platform.</b>"
            "<div class='sm' style='color:var(--ink2);margin-top:6px'>"
            "Either there is none, or the banner is custom-built and carries "
            "no signature the scanner knows. Worth thirty seconds in a "
            "browser before it goes in a deck.</div></div>",
            fold=True, count="none found"))

    cm = scan.get("consent_mode_default")
    defaults = scan.get("consent_defaults") or {}
    cfg_rows = []
    # Defined outside the branch because the collapsed section header uses it
    # too, and a name that only exists on the happy path is a NameError
    # waiting for a scan with no container.
    _own = ""
    if gtm:
        ids = gtm.get("container_ids") or []
        # WHOSE CONTAINER IT IS — ESTABLISHED, NOT DECLARED.
        #
        # This started as the Implementation field off the form, which is a
        # person's answer to a question. With Tag Manager credentials it is a
        # fact instead: if one of our logins can read the container through
        # the API, we own it. The form value is the fallback for a run with no
        # credentials configured, and it says which of the two you are looking
        # at rather than presenting a guess as a reading.
        _vici = set(gtm.get("vici_owned") or [])
        _impl = str(want.get("implementation") or "").lower()
        _mapped = next((m for m in (_amap(i) for i in ids) if m), "")
        if _vici:
            _own = ("<span class='vown vown--vici' title='One of our Google "
                    "logins can read this container through the Tag Manager "
                    "API'>Vici owned</span>")
        elif _mapped:
            _own = ("<span class='vown vown--vici' title='On the Account Map: "
                    + e(_mapped) + "'>Vici owned</span>")
        elif gtm.get("audits") and any(
                (a_ or {}).get("status") == "error"
                for a_ in (gtm.get("audits") or {}).values()):
            # A CHECK THAT ERRORED IS NOT A CLIENT-OWNED CONTAINER.
            #
            # Every audit coming back "error" was rendering as "Client owned —
            # no authorized Vici login can see this container", which is a
            # statement about the CLIENT made from a failure on OUR side. It
            # is the same rule the rest of this codebase runs on: a Need
            # Access describes the run, never the site. If the Tag Manager
            # call did not complete, the honest answer is that we do not know
            # yet — and the reason is on the row, because the most common
            # cause is a module or a credential missing on this deployment.
            _err = next((str((a_ or {}).get("detail") or "")
                         for a_ in (gtm.get("audits") or {}).values()
                         if (a_ or {}).get("status") == "error"), "")
            _own = ("<span class='vown vown--hold' title='"
                    + e(_err or "The Tag Manager check did not complete")
                    + "'>owner unknown</span>")
        elif gtm.get("audits"):
            _own = ("<span class='vown vown--client' title='No authorized "
                    "Vici login can see this container'>Client owned</span>")
        elif "vici" in _impl or _impl == "gtm":
            _own = ("<span class='vown vown--vici' title='From the "
                    "Implementation field on the audit, not an API read'"
                    ">Vici owned<span style='opacity:.7'> (stated)</span>"
                    "</span>")
        elif "client" in _impl:
            _own = ("<span class='vown vown--client' title='From the "
                    "Implementation field on the audit, not an API read'"
                    ">Client owned<span style='opacity:.7'> (stated)</span>"
                    "</span>")
        else:
            _own = ""
        _read = int(gtm.get("tags_read") or 0)
        _readbit = (f" <span class='vsrc' title='Read through the Tag Manager "
                    f"API — this is the published configuration, not an "
                    f"inference from the page'>&#10003; {_read} tags read via "
                    f"API</span>" if _read else "")
        cfg_rows.append([
            "Google Tag Manager" + (f" {_own}" if _own else ""),
            _chip("found", "ok") if gtm.get("found") else _chip("not found", "hold"),
            ", ".join(f"<code>{e(i)}</code>" for i in ids) + _readbit or "—"])
    if gtm.get("found"):
        _go = list(gtm.get("gtag_outside") or [])
        _gtrunc = bool(gtm.get("gtag_scan_truncated"))
        cfg_rows.append([
            "gtag('config') outside the container" + _t("gtag_outside"),
            (_chip("not checked", "hold") if _gtrunc else
             (_chip("found", "bad") if _go else _chip("none", "ok"))),
            ("The captured page source hit the extension's 400 KB limit, so "
             "the whole page was not read." if _gtrunc else
             (", ".join(f"<code>{e(i)}</code>" for i in _go)
              + " &mdash; Google is ending support for this combination"
              if _go else "&mdash;"))])
    cfg_rows.append([
        "Consent Mode default",
        _chip("set", "ok") if cm is True else
        (_chip("not set", "bad") if cm is False else _chip("unknown", "hold")),
        ", ".join(f"<code>{e(k)}={e(v)}</code>"
                  for k, v in sorted(defaults.items())) or "—"])
    cfg_rows.append([
        "Banner appears on load",
        _chip("yes", "ok") if scan.get("banner_visible") is True else
        (_chip("no", "bad") if scan.get("banner_visible") is False
         else _chip("not tested", "hold")),
        "—"])

    # WHAT THE SCAN GOT TO TRY IS NOT A PROPERTY OF THE SITE.
    #
    # Accept, Reject and GPC were three more rows in this table, each with an
    # em-dash in the Detail column, which made them read as three more findings
    # about the client. They are findings about the RUN — and they are the
    # three things that decide whether the empty tables further down mean
    # "clean" or "never looked". A chip row says that in one line instead of
    # three rows of nothing.
    # A CARRIED STEP IS A TICK WITH A DATE ON IT, NOT A PLAIN TICK.
    #
    # Carrying the GPC result forward stops us asking for a re-run we do not
    # need, and it must never read as though this run did the work. The date
    # is the whole difference.
    def _when(key):
        w = scan.get(key)
        return f" (from {str(w)[:16]})" if w else ""
    steps = _steps([
        ("Accept clicked", scan.get("accept_clicked"), ""),
        ("Reject clicked", scan.get("reject_tested"),
         _when("reject_carried_at")),
        ("GPC signal sent", scan.get("gpc_tested"), _when("gpc_carried_at"))])
    # HOW MUCH TRAFFIC THE RECORDER ACTUALLY SAW.
    #
    # A capture came back with the page's HTML and an empty request list, and
    # every section below read "nothing fired" — the same words a clean site
    # gets. The count is the difference between the two, so it is on screen
    # next to the steps rather than buried in a payload nobody opens.
    # ONE TOTAL WAS NOT ENOUGH.
    #
    # "105 requests recorded" next to "nothing fired" is a contradiction, and
    # a single total cannot say WHICH of the four passes recorded them — so it
    # proved the recorder attached and nothing else. Split by pass, the answer
    # is one glance: requests on the GPC load and none on the pre-consent load
    # is a different bug from requests everywhere and no classification.
    #
    # The split was already being stored. It was only ever a rendering
    # decision not to show it, which is the worst kind of missing diagnostic:
    # the data was on disk the whole time.
    _cc = scan.get("capture_counts") or {}
    _seen = sum(_cc.values()) if _cc else None
    _count_bit = ""
    if _seen is not None:
        _bits = " · ".join(
            f"{_lbl} {_cc.get(_k, 0):,}"
            for _k, _lbl in (("pre", "pre-consent"), ("post", "after accept"),
                             ("reject", "after reject"), ("gpc", "GPC")))
        _count_bit = (
            f"<span class='vstep vstep--{'y' if _seen else 'n'}' "
            f"style='margin-left:auto;margin-right:0' title='{e(_bits)}'>"
            f"<i>{'&#10003;' if _seen else '&#10005;'}</i>"
            f"{_seen:,} request{'s' if _seen != 1 else ''} recorded "
            f"<span style='color:var(--muted);font-weight:400'>"
            f"({e(_bits)})</span></span>")

    # RECORDED BUT NOT CLASSIFIED IS ITS OWN FAILURE.
    #
    # Traffic was captured and none of it matched a known ad or analytics
    # endpoint. On a site with a Tag Manager container that is very close to
    # impossible, and every section below reports it as "nothing fired" —
    # which is the same sentence a genuinely clean site gets. A graceful
    # degradation needs something loud somewhere else, or it is just a silent
    # failure with good manners.
    _classified = (len(scan.get("pre_consent") or [])
                   + len(scan.get("post_reject") or [])
                   + len(scan.get("gpc_fires") or [])
                   + len(scan.get("post_consent") or []))
    _mismatch = bool(_seen and not _classified
                     and (scan.get("gtm") or {}).get("found"))
    parts.append(_sec(
        "Tag Manager setup",
        _checklist(cfg_rows)
        + f"<div class='card' style='margin-top:10px;display:flex;"
          f"align-items:center;flex-wrap:wrap;gap:6px 0'>"
          f"<span class='sm' style='color:var(--muted);margin-right:16px'>"
          f"Steps this run completed</span>"
        + steps + _count_bit + "</div>"
        + ("<div class='card' style='margin-top:9px;border-left:3px solid "
           "var(--critical);color:#8a1c16'><b>This run watched no traffic.</b> "
           "The browser returned the page's HTML but recorded zero network "
           "requests, which a real page load cannot do &mdash; the recorder "
           "did not attach. Every &ldquo;nothing fired&rdquo; below is that, "
           "not a clean site. Run the capture again.</div>"
           if scan.get("no_requests_recorded") else "")
        + (f"<div class='card' style='margin-top:9px;border-left:3px solid "
           f"var(--critical);color:#8a1c16'><b>Traffic was recorded and none "
           f"of it was recognized.</b> {_seen:,} requests were captured on a "
           f"site running a Tag Manager container, and not one matched a "
           f"known ad or analytics endpoint. That is a fault in this run, not "
           f"a clean site &mdash; treat every &ldquo;nothing fired&rdquo; "
           f"below as unmeasured.</div>" if _mismatch else "")
        + (("<details style='margin-top:9px'><summary class='sm' "
            "style='cursor:pointer;color:var(--blue)'>What the browser "
            "recorded &mdash; one per host</summary>"
            "<div class='card' style='margin-top:6px'>"
            + "".join(f"<div class='vurl'>{e(u)}</div>"
                      for u in (scan.get("unmatched_sample") or []))
            + "</div></details>")
           if scan.get("unmatched_sample") else ""),
        "", tip="gtm", fold=True,
        # WHOSE CONTAINER, ON THE LINE THAT NAMES IT.
        #
        # Ownership decides who does the work, and it was only visible after
        # opening the section — so the collapsed line gave you an id and left
        # the one operational question about it unanswered. The badge is the
        # same one the work order uses, so the two read as the same fact.
        count=((e(", ".join((scan.get("gtm") or {}).get("container_ids") or []))
                or "no container")
               + ((" " + _own) if _own else ""))))

    # -------------------------------------------------- container contents
    #
    # WHAT IS IN THE CONTAINER, not what the page happened to fetch.
    #
    # Every other section on this page is observation: we watched a page load
    # and recorded what it contacted. This one is configuration — the tag
    # list, the triggers, and whether each tag declares that it waits for
    # consent. Those are different questions, and the gap between them is
    # where the work is: a tag configured and never firing, a tag firing that
    # nobody knew was there, a container where Consent Mode is set and twelve
    # non-Google tags have no consent check at all.
    #
    # Only appears when the API answered. A fingerprint guess dressed up in
    # this shape would be the worst of both.
    _auds = [a_ for a_ in (gtm.get("audits") or {}).values()
             if a_.get("status") == "ok"]
    if _auds:
        _ccards = []
        for a_ in _auds:
            _tags = a_.get("tags") or []
            _gated = [t for t in _tags
                      if str(t.get("consent_status")) == "NEEDED"]
            _live = [t for t in _tags if not t.get("paused")]
            # Group by vendor, because a work order is per vendor and a tag
            # list of twenty-nine is not readable as a list of twenty-nine.
            _byv = {}
            for t in _tags:
                _byv.setdefault(t.get("vendor") or "Unidentified", []).append(t)
            _rows2 = []
            for _v, _ts in sorted(_byv.items(),
                                  key=lambda kv: (-len(kv[1]), kv[0])):
                _g = [t for t in _ts if str(t.get("consent_status")) == "NEEDED"]
                _p = [t for t in _ts if t.get("paused")]
                _trigs = {}
                for t in _ts:
                    for d in t.get("trigger_detail") or []:
                        _trigs[str(d.get("type") or "?").lower()] = \
                            _trigs.get(str(d.get("type") or "?").lower(), 0) + 1
                _kind, _lbl = (("ok", "gated") if _g and len(_g) == len(_ts)
                               else ("warn", f"{len(_g)} of {len(_ts)} gated")
                               if _g else ("bad", "not gated"))
                _bits = [f"{len(_ts)} tag{'s' if len(_ts) != 1 else ''}"]
                if _p:
                    _bits.append(f"{len(_p)} paused")
                _bits += [f"{n} {k}" for k, n in sorted(_trigs.items())]
                _rows2.append(
                    f"<li><span class='vb vb--{_kind}'>{e(_lbl)}</span>"
                    f"<div><b>{e(_v)}</b> "
                    f"<span class='vev'>{e(_DOT.join(_bits))}</span>"
                    + "".join(
                        f"<div class='vurl'>{e(t.get('name') or '?')}"
                        + (" — paused" if t.get("paused") else "")
                        + (f" — {e(', '.join(t.get('firing_triggers') or []))}"
                           if t.get("firing_triggers") else "")
                        + "</div>" for t in _ts[:12])
                    + "</div></li>")
            _ccards.append(
                f"<div class='vprodc'><div class='vprodh'>"
                f"<b>{e(a_.get('public_id') or '?')}</b>"
                f"<span class='vcount'>{len(_tags)} tags</span>"
                f"<span class='vb vb--{'ok' if len(_gated) == len(_tags) and _tags else ('warn' if _gated else 'bad')}'>"
                f"{len(_gated)} with a consent check</span>"
                + (f"<span class='vev'>{e(a_.get('account_name') or '')}"
                   f"</span>" if a_.get("account_name") else "")
                + f"</div><ul>{''.join(_rows2)}</ul></div>")
        _tags_total = sum(len(a_.get("tags") or []) for a_ in _auds)
        _cm_note = ""
        if scan.get("consent_mode_default") is True:
            _ungated_n = sum(1 for a_ in _auds for t in (a_.get("tags") or [])
                             if str(t.get("consent_status")) != "NEEDED")
            if _ungated_n:
                _cm_note = (
                    f"<div class='card' style='margin-top:9px;border-left:"
                    f"3px solid var(--gold);color:#8a5d05'>Consent Mode covers "
                    f"Google tags only. {_ungated_n} other tag"
                    f"{'s' if _ungated_n != 1 else ''} in "
                    f"{'these containers' if len(_auds) != 1 else 'this container'} "
                    f"have no per-tag consent check, so the defaults do not "
                    f"gate them.</div>")
        parts.append(_sec(
            "Tag Manager setup",
            "".join(_ccards) + _cm_note,
            "The published configuration, read through the Tag Manager API — "
            "what is set up, as against what the page was observed doing.",
            tip="gtm", fold=True,
            count=f"{_tags_total} tag{'s' if _tags_total != 1 else ''}"))

    # ----------------------------------------------------------- the trackers
    # Built once, at the top, so the tile and this table cannot disagree.
    # Per page where we have pages, because "which page was this on" is the
    # first question anyone asks about an ungated pixel.
    pre = _pre_all
    # AN EMPTY TABLE AND A CLEAN ONE LOOK IDENTICAL.
    #
    # "No trackers listed under Fired after Reject" reads as a pass. It is a
    # pass only if Reject was actually clicked; if there was no banner to
    # click, the same empty table means nothing was tested. Each of these
    # three sections says which of the two it is, always.
    def fired(title, items, tested, note, untested, tip=None, idle="not tested"):
        body = _trackers(items, page_col=(bool(pages) and title.endswith(
            "before consent")))
        if not body:
            body = (f"<div class='card' style='border-left:3px solid "
                    f"var(--gold)'>{untested}</div>" if not tested
                    else "<div class='card' style='border-left:3px solid "
                         "var(--good)'><b>Nothing fired.</b></div>")
        # EVERY ONE OF THESE IS EVIDENCE, so it folds. The count on the
        # closed summary is what makes that safe: "Fired before consent (0)"
        # is an answer, and nobody has to open it to get one.
        return _sec(title, body, note, tip=tip, fold=True,
                    count=(f"{len(items)} tag{'s' if len(items) != 1 else ''}"
                           if tested else idle))

    parts.append(fired(
        "Tracking before they say OK", pre, not basic,
        "Read the badge, not the row count — an expected cookieless ping sits "
        "in the same list as a real ungated fire.",
        "Not tested: this scan ran without a browser, so nothing was watched "
        "as the page loaded.", tip="pre_consent"))

    reject_why = ("Not tested: this scan ran without a browser."
                  if basic else
                  "No banner on this site, so there's no Reject to test."
                  if not (scan.get("cmps") or []) else
                  "Not tested: a consent platform was found but the scan "
                  "could not locate a Reject control on its banner.")
    _rej_block = fired(
        "Tracking after they say no", scan.get("post_reject") or [],
        scan.get("reject_tested"),
        "Tags that still fire after a visitor clicks Reject.",
        reject_why, tip="reject",
        idle="no banner" if not basic and not (scan.get("cmps") or []) else "not tested")

    gpc_states = _gpc_states(want.get("states") or scan.get("states") or [])
    gpc_why = ("Not tested: this scan ran without a browser." if basic else
               f"Not applicable: none of the states this client sells in "
               f"({e(', '.join(want.get('states') or scan.get('states') or [])) or 'none recorded'}) "
               f"require Global Privacy Control to be honored."
               if not gpc_states else
               f"Not tested, although {e(', '.join(gpc_states))} "
               f"{'requires' if len(gpc_states) == 1 else 'require'} it. "
               f"That is ours to fix, not the client's.")
    # SIDE BY SIDE. Both are short lists about what a refusal did or did not
    # stop, and each was taking a full-width block of a wide screen to say
    # four things — so the two halves of one question sat a screen apart.
    _gpc_block = fired(
        "Tracking that ignores their opt-out", scan.get("gpc_fires") or [],
        scan.get("gpc_tested"),
        "Tags that fire for visitors whose browser sends an opt-out (GPC).", gpc_why, tip="gpc")
    parts.append(f"<div class='vgrid'><div>{_rej_block}</div>"
                 f"<div>{_gpc_block}</div></div>")

    # SEVENTEEN PAGES, ELEVEN VENDORS, ONE HUNDRED AND EIGHTY-SEVEN CHIPS.
    #
    # `post_consent` is merged across every scanned page, and this printed the
    # merged list verbatim — so a clean seventeen-page site produced the same
    # eleven names sixteen times over, filling a screen and a half to say
    # "eleven vendors waited for a choice". The page count is the interesting
    # part of the repetition, so it is kept as a number on the chip and the
    # rest goes.
    _after_raw = [(x.get("vendor") if isinstance(x, dict) else x)
                  for x in (scan.get("post_consent") or [])]
    _after_n = {}
    for _v in _after_raw:
        if _v:
            _after_n[_v] = _after_n.get(_v, 0) + 1
    after = sorted(_after_n)
    if after:
        # A LIST OF NAMES IS NOT A TABLE. One column under a full-width navy
        # header, for three words per row — it took the visual weight of the
        # sections that carry a problem, and this is the section where nothing
        # is wrong.
        parts.append(_sec(
            "Tracking that waits for OK",
            "<div class='card'><div style='display:flex;gap:8px;"
            "flex-wrap:wrap'>"
            + "".join(
                f"<span class='amark amark--ok'>{e(v)}"
                + (f"<span style='opacity:.65;font-weight:400'> &times;"
                   f"{_after_n[v]}</span>" if _after_n[v] > 1 else "")
                + "</span>" for v in after)
            + "</div></div>",
            f"{len(after)} vendor{'s' if len(after) != 1 else ''} waited for a "
            f"choice, which is the behavior being asked for. The count is how "
            f"many scanned pages each was seen on.",
            fold=True,
            count=f"{len(after)} vendor{'s' if len(after) != 1 else ''}"))

    # ------------------------------------------------------------- products
    #
    # THE STANDALONE SCANNER'S LAYOUT, BECAUSE IT WAS RIGHT.
    #
    # A four-column table gave a product row a name, a count and two empty
    # cells, and gave a pixel row a badge marooned in the third column with
    # its evidence in the fourth — so the eye crossed the full page width to
    # join a status to the thing it was about. The original tool puts the
    # badge FIRST, hard against the pixel name, and groups the pixels inside a
    # bordered card headed by their product. Same information, one glance.
    #
    # The wording is the original's too: "configured, not firing" is what a
    # tag in the container that never made a request is, and "never fired"
    # implied a longer observation than one page load.
    prods = scan.get("products") or []
    if prods or bought:
        def _pxbadge(px):
            if px.get("fired_pre"):
                return ("bad", "fires pre-consent") if not _no_cmp \
                    else ("neutral", "ungated")
            if px.get("fired_post"):
                return ("ok", "post-consent")
            if px.get("configured") is True:
                return ("warn", "configured, not firing")
            if px.get("configured") is False:
                return ("bad", "not found")
            return ("bad", "not seen")

        cards = []
        for p in sorted(prods, key=lambda x: str(x.get("product") or "")):
            pix = p.get("pixels") or []
            name = p.get("product") or "?"
            n_fired = int(p.get("fired") or 0)
            n_total = len(pix) or int(p.get("expected") or 0)
            head_kind, head_txt = (
                ("ok", "firing") if n_fired and n_fired == n_total
                else ("bad", "missing") if not n_fired
                else ("warn", "partial"))
            lis = []
            for px in pix:
                kind, stx = _pxbadge(px)
                bits = []
                if px.get("containers"):
                    # Just the container id. "GTM GTM-K4SZBGQZ" said GTM
                    # twice, which is what happens when a label and the thing
                    # it labels both carry the prefix.
                    bits.append(f"<span class='vsrc' title='Found in this "
                                f"published GTM container'>"
                                f"{e(', '.join(px['containers']))}</span>")
                if px.get("severity_note"):
                    bits.append(f"<span class='vev'>{e(px['severity_note'])}"
                                f"</span>")
                url = (f"<div class='vurl'>{e(px['sample_url'][:180])}</div>"
                       if px.get("sample_url") else "")
                lis.append(
                    f"<li><span class='vb vb--{kind}'>{e(stx)}</span>"
                    + (_t("configured") if px.get("configured") is True else "")
                    + f"<div><b>{e(px.get('name') or '?')}</b> "
                    + " ".join(bits) + url + "</div></li>")
            cards.append(
                f"<div class='vprodc'><div class='vprodh'><b>{e(name)}</b>"
                + (f"<span class='vcount'>{n_fired}/{n_total}</span>"
                   if n_total > 1 else "")
                + f"<span class='vb vb--{head_kind}'>{e(head_txt)}</span>"
                + (f"<span class='vev'>on the account</span>"
                   if name in bought else "")
                + "</div><ul>" + ("".join(lis) or
                                  "<li><span class='vb vb--bad'>no pixels "
                                  "seen</span><div>Nothing matching this "
                                  "product was observed.</div></li>")
                + "</ul></div>")
        # A product on the account that the scan never even listed. Absent is
        # unknown, never off — but a bought product with no record at all is
        # the one case where the absence IS the finding.
        for name in sorted(bought - {p.get("product") for p in prods}):
            cards.append(
                f"<div class='vprodc'><div class='vprodh'><b>{e(name)}</b>"
                f"<span class='vb vb--bad'>missing</span>"
                f"<span class='vev'>on the account</span></div>"
                f"<ul><li><span class='vb vb--bad'>not found</span>"
                f"<div>Nothing matching this product fired, and nothing "
                f"matching it is in the page source or the published "
                f"container.</div></li></ul></div>")
        parts.append(_sec(
            "Pixels for what they bought",
            "".join(cards),
            "Starts from what was bought, so a pixel they pay for that never "
            "fires is visible — a scan that only reports what it found cannot "
            "show you that.", tip="product", fold=True,
            count=f"{len(cards)} product{'s' if len(cards) != 1 else ''}"))

    # ---------------------------------------------------------- state laws
    #
    # ONE CARD PER STATE, NOT ONE TABLE OF EVERY ROW FOR EVERY STATE.
    #
    # The question a reader arrives with is "are we OK in California" — and
    # the answer to that is a card: the law's name, what it asks for, and how
    # each requirement came out. As a flat four-column table sorted by state
    # they had to gather four rows out of twenty themselves, and the state
    # column repeated the same two letters down the page while the thing that
    # differed sat in a 60%-wide Detail cell.
    #
    # This is also where the count comes from. California asks for three
    # separate things and the old table gave each of them a row indistinguish-
    # able from Colorado's one, so a site failing all three CA requirements
    # and passing everywhere else looked like a site with a scattering of
    # problems rather than one state going badly wrong.
    st = scan.get("state_checks") or []
    if st:
        from engine.consent.state_checks import (STATE_CHECKS as _SC,
                                                 LAST_REVIEWED as _REV,
                                                 UPCOMING as _UP)
        _by_state = {}
        for c in st:
            _by_state.setdefault(str(c.get("state") or "—"), []).append(c)
        _MARK = {"pass": ("m--ok", "\u2713"), "fail": ("m--no", "\u2717"),
                 "warn": ("m--w", "!"), "unknown": ("m--u", "?")}
        cards, _kinds = [], {}
        # US first — it is the baseline everything else sits on top of — then
        # the worst-off states, because a card that is all ticks is not the
        # one anybody needs to read first.
        def _rank(k):
            rows = _by_state[k]
            bad = sum(1 for r in rows
                      if str(r.get("status") or "").lower() == "fail")
            return (0 if k == "US" else 1, -bad, k)
        _first = next((k for k in sorted(_by_state, key=_rank) if k != "US"), "")
        for stt in sorted(_by_state, key=_rank):
            rows = _by_state[stt]
            cfg = _SC.get(stt) or {}
            _n_bad = sum(1 for r in rows
                         if str(r.get("status") or "").lower() == "fail")
            _n_warn = sum(1 for r in rows
                          if str(r.get("status") or "").lower() == "warn")
            kind = "bad" if _n_bad else ("warn" if _n_warn else "ok")
            lis = []
            for c in sorted(rows, key=lambda x: (
                    {"fail": 0, "warn": 1, "unknown": 2}.get(
                        str(x.get("status") or "").lower(), 3),
                    str(x.get("check") or ""))):
                cls, sym = _MARK.get(str(c.get("status") or "").lower(),
                                     ("m--u", "?"))
                lis.append(f"<li><span class='m {cls}'>{sym}</span>"
                           f"<span class='rq'>{e(c.get('check') or '—')}"
                           f"<i>{e(c.get('detail') or '')}</i></span></li>")
            _nm = cfg.get("name") or ("Every US site" if stt == "US" else stt)
            _lw = cfg.get("law") or ("FTC Act \u00a75 baseline"
                                     if stt == "US" else "")
            _head = (f"<b>{e(_nm)}</b>"
                     f"<span class='law'>{e(_lw)}</span>"
                     + (f"<span class='vb vb--bad'>{_n_bad} failing</span>"
                        if _n_bad else
                        (f"<span class='vb vb--hold'>{_n_warn} to check</span>"
                         if _n_warn else
                         "<span class='vb vb--ok'>clear</span>")))
            _foot = ""
            if cfg.get("cite") or cfg.get("verify") or cfg.get("notes"):
                _bits = []
                if cfg.get("notes"):
                    _bits.append(e(cfg["notes"]))
                if cfg.get("verify"):
                    _bits.append("Sources conflicted on the effective date at "
                                 "last review \u2014 confirm with counsel.")
                if cfg.get("cite"):
                    _bits.append(e(cfg["cite"]))
                _foot = f"<div class='vlaw-f'>{' '.join(_bits)}</div>"
            _kinds[stt] = kind
            cards.append(f"<div class='vlaw{' on' if stt == _first else ''} vlaw--{kind}'" + ("" if stt == "US" else f" data-st='{e(stt)}'") + ">"
                         f"<div class='vlaw-h'>{_head}</div>"
                         f"<ul>{''.join(lis)}</ul>{_foot}</div>")
        # A STATE WE DO NOT CHECK MUST BE SAID OUT LOUD, or a client in
        # Georgia cannot tell "we looked and there is nothing to check" from
        # "we forgot to look".
        _asked = [x for x in (want.get("states") or [])]
        _unchecked = [x for x in _asked if x not in _by_state]
        _note = ((f"{', '.join(_asked)} · " if _asked else "")
                 + (f"no state law for {', '.join(_unchecked)} · "
                    if _unchecked else "")
                 + f"Law map last reviewed {_REV} · not legal advice")
        # kiri 1/2 "more visual? map?": a US tile map next to the cards. Click a state for its card.
        _ask = set(_asked)
        tiles = "".join(
            f"<b style='grid-area:{r + 1}/{c + 1}' class='{_kinds.get(s_, 'law' if s_ in _SC else 'soon' if s_ in _UP else '')}"
            f"{' ask' if s_ in _ask else ''}{' on' if s_ == _first else ''}'"
            + (f" data-s='{s_}' data-tip='{e((_SC.get(s_) or {}).get('name') or s_)}'" if s_ in _kinds
               else f" data-tip='{e(_UP[s_])}'" if s_ in _UP else "")
            + f">{s_}</b>" for s_, r, c in _TILES)
        _key = "".join(f"<span><i style='background:{b}'></i>{t}</span>" for b, t in (
            ("#F2B3BD", "Failing"), ("#F7DFA8", "To check"), ("#BFE8CF", "Clear"), ("#DCE6F2", "Has a law, not targeted"), ("#fff;border:1.5px dashed #9AA5B4", "Law coming"), ("#EEF1F5", "No state law")))
        parts.append(_sec("State laws",
                          f"<div class='vmapw'><div class='vmap{' us-' + _kinds['US'] if 'US' in _kinds else ''}'>"
                          + (f"<b class='vmap-us {_kinds['US']}'>All US</b>" if "US" in _kinds else "")
                          + f"<div class='vmap-g'>{tiles}</div>"
                          f"<div class='vmap-k'>{_key}</div></div>"
                          f"<div class='vmap-c'>{''.join(cards)}</div></div>"
                          "<script>document.querySelectorAll('.vmap-g b[data-s]').forEach(function(t){t.onclick=function(){"
                          "document.querySelectorAll('.vmap-g b.on,.vmap-c .vlaw.on').forEach(function(x){x.classList.remove('on')});"
                          "t.classList.add('on');var c=document.querySelector(\".vmap-c .vlaw[data-st='\"+t.dataset.s+\"']\");if(c)c.classList.add('on');}})</script>",
                          "", tip="state", hover=_note))
    elif want.get("states"):
        parts.append(_sec(
            "State laws",
            f"<div class='card'>No per-state results were recorded for "
            f"{e(', '.join(want['states']))}.</div>"))

    # ------------------------------------------------------------ every page
    #
    # EXPANDABLE, BECAUSE "WHICH PAGE" IS THE FIRST QUESTION.
    #
    # The table said "3 before consent" and stopped, so finding out WHICH
    # three meant scrolling back to a merged list and matching URLs by eye.
    # The standalone tool opens each page and shows its own pixels; this is
    # that, from the per-page scans we have been storing all along and
    # rendering as two numbers.
    if len(pages) > 1:
        cards = []
        for pg in pages:
            sc = pg.get("scan") or {}
            _u = pg.get("url") or "?"
            _role = pg.get("role") or ""
            if pg.get("error"):
                cards.append(
                    f"<details class='vpage'><summary>"
                    f"<span class='vb vb--bad'>scan failed</span>"
                    f"<b>{e(_u)}</b><span class='vev'>{e(_role)}</span>"
                    f"</summary><div class='vbody'><div class='vev'>"
                    f"{e(pg['error'])}</div></div></details>")
                continue
            _pre = sc.get("pre_consent") or []
            _rej = sc.get("post_reject") or []
            _real = [h for h in _pre
                     if str(h.get("severity") or "").lower() not in
                     ("info", "informational")]
            _kind = "bad" if _real else ("warn" if _pre else "ok")
            _lbl = (f"{len(_real)} before consent" if _real
                    else ("nothing before consent" if sc.get("mode") == "full"
                          else "not tested"))
            body = _trackers(_pre) if _pre else (
                "<div class='vev' style='padding:4px 0'>No known ad or "
                "analytics endpoint was contacted before consent on this "
                "page.</div>")
            if _rej:
                body += ("<div class='csec'><h2>After reject</h2></div>"
                         + _trackers(_rej))
            cards.append(
                f"<details class='vpage'><summary>"
                f"<span class='vb vb--{_kind}'>{e(_lbl)}</span>"
                f"<b>{e(_u)}</b>"
                + (f"<span class='vev'>{e(_role)}</span>" if _role else "")
                + (f"<span class='vsrc'>{e(sc.get('mode') or '?')}</span>")
                + f"</summary><div class='vbody'>{body}</div></details>")
        parts.append(_sec(
            "Pages scanned",
            "".join(cards),
            "A conversion page is where conversion pixels actually fire, so "
            "it is the page most likely to carry an ungated one. Open one to "
            "see what fired on it.",
            fold=True, count=f"{len(pages)} pages"))

    # ------------------------------------------------------------ opt-out
    if scan.get("optout_link"):
        parts.append(_sec(
            "Opt-out link",
            f"<div class='card'>Matched: <b>{e(scan['optout_link'])}</b></div>",
            "Presence only — whether the link actually works is a human "
            "check.", tip="optout"))

    return _shell(f"Consent — {client}", "".join(parts),
                  heading="Consent scan", crumbs=crumbs,
                  sub="Who fires before the cookie banner? We name names.")

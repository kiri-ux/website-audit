"""
Report renderer.

Viz decisions (dataviz method, in order):
  1. FORM. Overall score = a single headline number → hero figure, not a chart.
     Section scores = magnitude across ~16 named categories → horizontal bars.
     Severity mix = an ORDERED scale (Critical>High>Medium>Low) → ordinal ramp,
     not a categorical palette.
  2. COLOR BY JOB. Section bars: sequential single hue (magnitude). Severity:
     ordinal blue ramp. Status chips: the reserved status palette, always with a
     text label so color never carries meaning alone.
  3. VALIDATED. The 4-step ordinal ramp passes all checks in light AND dark
     (validate_palette.js --ordinal). The status palette is NOT used as an
     adjacent categorical set — it FAILS that gate (serious↔warning ΔE 13.6).
"""
from __future__ import annotations
import html as _h
import json
from collections import Counter

SEV_ORDER = ["Critical", "High", "Medium", "Low", "Opportunity"]
STATUS_ORDER = ["Fail", "Not Implemented", "Warning", "Pass", "Info",
                "Need Access", "N/A"]

SECTION_NAMES = {
    "ANA": "Analytics & Tracking", "GSC": "Search Console", "GA4": "Google Analytics 4",
    "TECH": "Technical SEO", "URL": "URL Structure", "SEC": "HTTPS & Security",
    "CANON": "Canonicalization", "PERF": "Performance & CWV", "ONP": "On-Page SEO",
    "MOB": "Mobile SEO", "SCHEMA": "Structured Data", "INTL": "International SEO",
    "HTML": "HTML & Code Quality", "EEAT": "E-E-A-T", "GEO": "AI Search (GEO)",
    "OFF": "Off-Page & Authority", "CONS": "Consent & Privacy",
}
# kiri 1/2: one icon per area on the full audit tiles (svg path data, 24px grid)
AREA_ICON = {
    "ANA": "M4 20V10M10 20V4M16 20v-7M22 20H2", "GSC": "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM21 21l-5-5",
    "GA4": "M3 3v18h18M7 15l4-4 3 3 5-6", "TECH": "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19 12h2M3 12h2M12 3v2M12 19v2M17 7l1.5-1.5M5.5 18.5 7 17M17 17l1.5 1.5M5.5 5.5 7 7",
    "URL": "M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1",
    "SEC": "M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4", "CANON": "M12 2 2 7l10 5 10-5zM2 17l10 5 10-5M2 12l10 5 10-5",
    "PERF": "M13 2 3 14h9l-1 8 10-12h-9z", "ONP": "M14 3H6v18h12V7zM14 3v4h4M9 13h6M9 17h4",
    "MOB": "M7 2h10v20H7zM11 18h2", "SCHEMA": "M8 3H5v18h3M16 3h3v18h-3",
    "INTL": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18",
    "HTML": "m8 8-4 4 4 4M16 8l4 4-4 4M13.5 6l-3 12", "EEAT": "M12 15a6 6 0 1 0 0-12 6 6 0 0 0 0 12zM8.5 14 7 22l5-3 5 3-1.5-8",
    "GEO": "M12 3l2 5 5 2-5 2-2 5-2-5-5-2 5-2zM19 15l1 2 2 1-2 1-1 2-1-2-2-1 2-1z",
    "OFF": "M7 17a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM17 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM10 14l4-5",
    "CONS": "M12 3a9 9 0 1 0 9 9 4 4 0 0 1-4-4 4 4 0 0 1-5-5z",
}
# Fixes that take an afternoon, not a project (summarise.EFFORT: one server change / hours).
QUICK = {"SEC", "CANON", "TECH", "HTML", "ANA"}

ORDER = ["ANA", "GSC", "GA4", "TECH", "URL", "SEC", "CANON", "PERF", "ONP",
         "MOB", "SCHEMA", "INTL", "HTML", "EEAT", "GEO", "OFF", "CONS"]



# NO EM DASHES ANYWHERE IN THE OUTPUT.
#
# House style, and it has to be enforced HERE rather than by editing strings.
# Plenty of this copy is not ours to edit: the judgment layer writes evidence
# at scan time, and a rule in a prompt is a request, not a guarantee. One
# substitution at the escape boundary catches every path into the document,
# including text that has not been written yet.
#
# En dashes go too. They are the same typographic gesture and read as an
# inconsistency when only half of them are converted.
import re


def _dashes(t: str) -> str:
    return (t.replace("\u2014", "-").replace("\u2013", "-")
             .replace("&mdash;", "-").replace("&ndash;", "-"))


# ---------------------------------------------------------------- extension
#
# THE ID IS PINNED, WHICH IS THE ONLY REASON A LINK CAN EXIST.
#
# An unpacked Chrome extension normally gets a different id on every machine,
# derived from the folder path — so no page could ever link to it. Putting a
# `key` in the manifest fixes the id everywhere, and popup.html is declared
# web-accessible, so this href works from any page on any of our machines.
#
# It is the FALLBACK, not the main path. When the extension's content script
# is present it reveals a real button that starts the job in one click and
# needs no id at all. The link is for the case that button cannot cover: an
# extension that is installed but out of date, so the script that would have
# revealed the button is not in it yet. That is precisely the state somebody
# is in right after we ship a change, and it used to leave them reading
# "download it and unzip it" about an extension already in their toolbar.
EXTENSION_ID = "pllpocohmdkjddlhneimecdhfdhelnce"


def extension_link(run: str, audit_id: str = "", url: str = "") -> str:
    """A link that opens the Site Scanner popup in a tab, pre-filled."""
    from urllib.parse import urlencode
    q = urlencode({k: v for k, v in
                   (("run", run), ("audit", audit_id), ("url", url)) if v})
    return f"chrome-extension://{EXTENSION_ID}/popup.html?{q}"


def e(x):
    return _dashes(_h.escape(str(x if x is not None else "")))


# ---------------------------------------------------------------- console
def render_console(meta, sc, findings, catalog):
    st = Counter(f["status"] for f in findings.values())
    print("\n" + "=" * 78)
    print(f"  {meta['client']}  —  {meta['url']}")
    print(f"  {meta['pages_crawled']} pages crawled · {meta['coverage']} checkpoints "
          f"· {meta['duration_s']}s")
    print("=" * 78)
    o = sc["overall"]
    print(f"\n  OVERALL: {o['score'] if o['score'] is not None else '—'}/100  "
          f"({o['rating']})\n")
    print(f"  {'SECTION':<26}{'SCORE':>7}  {'RATING':<20}{'CHECKED':>8}{'FAIL':>6}")
    print("  " + "-" * 68)
    for k in ORDER:
        v = sc["sections"].get(k)
        if not v:
            continue
        s = v["score"]
        bar = "█" * round((s or 0) / 10) if s is not None else ""
        print(f"  {SECTION_NAMES[k]:<26}{(s if s is not None else '—'):>7}  "
              f"{v['rating']:<20}"
              f"{v.get('reviewed', v['checked']):>8}{v['failing']:>6}  {bar}")
    print("\n  STATUS MIX: " + " · ".join(f"{k} {st[k]}" for k in STATUS_ORDER if st[k]))
    print("=" * 78)



# kiri 1/2: one header card for every detail page (Pacing's Order Details):
# tab bar on top, client name + one meta line, then four status cells.
# The consent page imports this too.
HEAD_CSS = (
    ".ohd{margin:0 0 18px}.ohd .ctabs{border-radius:16px 16px 0 0;margin:0}"
    # overflow stays visible so the Other runs menu is not clipped (kiri 1/2)
    ".ocard{background:#fff;border-radius:0 0 16px 16px;box-shadow:var(--shadow,0 1px 2px rgba(16,24,40,.05),0 8px 24px -8px rgba(16,24,40,.12))}"
    ".ochk{border-radius:0 0 16px 16px;overflow:hidden}.ohd>.ocard:first-child .otop{border-radius:16px 16px 0 0}"
    ".ohd>.ocard:first-child{border-radius:16px}"
    ".otop .ract{float:right;margin:2px 0 0 12px}"
    ".otop{padding:18px 22px 16px;background:linear-gradient(180deg,#F5F8FC,#fff)}"
    ".otop-n{font:400 26px/1.2 Jost,Poppins,sans-serif;color:var(--navy,#0b2545)}"
    ".otop-m{display:flex;flex-wrap:wrap;align-items:center;gap:4px 10px;margin-top:4px;font-size:13px;color:var(--muted)}"
    ".otop-m a{color:var(--blue,#1C4C7E);font-weight:500}.otop-m i{width:4px;height:4px;border-radius:50%;background:#C4CCD6}"
    ".ochk{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-top:1px solid var(--line-2,#EEF1F5)}"
    ".oc{display:flex;align-items:center;gap:12px;padding:14px 20px;border-left:1px solid var(--line-2,#EEF1F5);transition:background .15s}"
    ".oc:first-child{border-left:0}.oc:hover{background:#F8FAFD}"
    ".oc>i{display:grid;place-items:center;flex:none;width:38px;height:38px;border-radius:50%;background:#EEF1F5;color:#7B8696;transition:transform .2s}"
    ".oc:hover>i{transform:rotate(-10deg) scale(1.08)}"
    ".oc>i svg{width:19px;height:19px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}"
    ".oc small{display:block;font-size:12px;color:var(--muted)}"
    ".oc b{display:block;font-size:17px;font-weight:600;color:var(--navy,#0b2545);line-height:1.25}"
    ".oc--bad>i{background:#FBE4E7;color:#C0392B}.oc--bad b{color:#A6192E}"
    ".oc--ok>i{background:#DDF3E6;color:#1E8A4C}.oc--ok b{color:#1E6B3F}"
    ".oc--mid>i{background:#FDF3DC;color:#A16207}.oc--mid b{color:#8A5A00}"
    ".oc--ring>i{background:none;width:44px;height:44px}.oc--ring>i svg{width:44px;height:44px;stroke:none;fill:none}"
    "@media (max-width:900px){.ochk{grid-template-columns:repeat(2,minmax(0,1fr))}.oc:nth-child(3){border-left:0}}"
)

# ---------------------------------------------------------------- html
CSS = """
/* kiri 1/2: full audit, "mad men elegant" - navy, gold, plum, quiet gradients */
.rcard{background:linear-gradient(180deg,#fff 70%,#FCFBF8);border-radius:16px;padding:22px 26px;margin:0 0 18px;
  box-shadow:0 1px 2px rgba(16,24,40,.05),0 8px 24px -8px rgba(16,24,40,.12)}
.hlbl{font:500 11px Poppins,sans-serif;letter-spacing:.18em;text-transform:uppercase;color:#8A94A6}
.ohero{background:radial-gradient(520px 300px at 92% -10%,rgba(241,180,52,.26),transparent 70%),radial-gradient(640px 360px at 100% 125%,rgba(120,40,110,.7),transparent 70%),linear-gradient(135deg,#002D58 0%,#003C74 60%,#0066B3 130%)!important;color:#fff}
.ohero .otop{background:none;display:grid;grid-template-columns:minmax(0,1fr) 220px;gap:24px;align-items:center;padding:30px 36px}
.ohero{position:relative}.ohero .otop>details,.ohero .otop>.ract{position:absolute;top:14px;right:16px;margin:0;float:none;z-index:3}
.ohero .hey{font:500 11px Jost,Poppins,sans-serif;letter-spacing:.28em;text-transform:uppercase;color:#F1B434}
.ohero .otop-n{font:300 40px/1.1 Jost,Poppins,sans-serif;color:#fff;margin-top:6px}
.ohero .otop-m{color:#A9BAD0;margin:8px 0 24px;gap:6px}.ohero .otop-m a{color:#DCE9FA}
.hnums{display:flex;flex-wrap:wrap;row-gap:12px}.hnums>div{padding:0 26px;border-left:1px solid rgba(241,180,52,.35)}
.hnums>div:first-child{padding-left:0;border:0}.hnums b{display:block;font:300 34px/1 Jost,Poppins,sans-serif}
.hnums span{font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:#A9BAD0}
.hero-l{grid-column:1}.hero-r{grid-column:2;text-align:center;padding-top:40px}.hring{width:170px;height:170px}.hring .onum{font:300 54px Jost,Poppins,sans-serif;fill:#fff}
.hrate{font:400 12px Jost,Poppins,sans-serif;letter-spacing:.2em;text-transform:uppercase;color:#F1B434;margin-top:6px}
.hdelta{font-size:12px;color:#A9BAD0;margin-top:2px}
.hcards{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;margin:0 0 18px}
.hc{background:linear-gradient(180deg,#fff 60%,#FBF9F4);border-radius:16px;padding:20px 24px;box-shadow:0 1px 2px rgba(16,24,40,.05),0 8px 24px -8px rgba(16,24,40,.12)}
.hc-h{display:flex;align-items:center;gap:10px;margin-bottom:12px}
svg.hi{width:20px;height:20px;fill:none;stroke:#F1B434;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.hc b{display:block;font:400 24px/1.2 Jost,Poppins,sans-serif;color:#002D58}.hc p{margin:6px 0 0;color:#667084;font-size:13px}
.spark{display:flex;align-items:flex-end;gap:6px;height:42px;margin-top:10px}
.spark i{flex:1;background:linear-gradient(180deg,#E6EBF2,#D5DDE8)}.spark i.on{background:linear-gradient(180deg,#F8D27A,#E0A21B)}
.hplan{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));margin-top:16px}
.hst{padding:0 24px;border-left:1px solid #EAE6DC}.hst:first-child{padding-left:0;border:0}
.hst-n{font:300 32px/1 Jost,Poppins,sans-serif;color:#F1B434}.hst:first-child .hst-n{color:#8A2E7E}
.hst h4{font:500 17px Jost,Poppins,sans-serif;color:#002D58;margin:6px 0 0}.hst small{color:#8A94A6;font-size:12px}
.hst ul{list-style:none;padding:0;margin:10px 0 0;font-size:13px;color:#344054}.hst li{padding:6px 0;border-top:1px solid #F0EDE6}
.hst details summary{list-style:none;cursor:pointer;font-size:12.5px;color:#0066B3;padding:6px 0 0}
.hst details summary::-webkit-details-marker{display:none}.hst details[open] summary{display:none}
.ax{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,0fr);align-items:start;column-gap:0;
  transition:grid-template-columns .5s cubic-bezier(.2,.7,.2,1),column-gap .5s cubic-bezier(.2,.7,.2,1)}
.ax.open{grid-template-columns:minmax(0,270px) minmax(0,1fr);column-gap:32px}
.ax-top{grid-column:1/-1;display:flex;align-items:center;margin-bottom:6px}
.ax-x{margin-left:auto;border:0;background:none;color:#8A94A6;font:500 12px Poppins,sans-serif;cursor:pointer;padding:6px 8px;border-radius:8px;opacity:0;pointer-events:none;transition:opacity .3s}
.ax-x:before{content:"✕  "}.ax-x:hover{background:#F6F4EE;color:#002D58}
.ax.open .ax-x{opacity:1;pointer-events:auto}
.rd{display:block;width:100%;max-width:600px;margin:0 auto;overflow:visible;transition:max-width .5s cubic-bezier(.2,.7,.2,1)}
.ax.open .rd{max-width:210px}
.rd-g{fill:none;stroke:#E6E9EF}.rd-s{stroke:#EEF1F5}.rd-p{fill:url(#rdg);stroke:#002D58;stroke-width:1.3}
.rl{cursor:pointer;outline:none}.rl circle{stroke:#fff;stroke-width:2;transition:r .3s}
.rl text{font:11px Poppins,sans-serif;fill:#475467;transition:opacity .3s}.rl tspan{font-weight:600}
.rl:hover text,.rl:focus text{fill:#002D58;font-weight:600}.rl:hover circle,.rl.hv circle{r:8}
.ax.open .rl text{opacity:0}.ax.open .rl circle{r:7}.ax.open .rl.on circle{r:12}.ax.open .rl.hv circle{r:10}
.rls{display:grid;grid-template-rows:0fr;opacity:0;transition:grid-template-rows .5s cubic-bezier(.2,.7,.2,1),opacity .4s .1s}
.rls>div{overflow:hidden;min-height:0}.ax.open .rls{grid-template-rows:1fr;opacity:1;margin-top:8px}
.ax .rli,.ax .ax-x{border:0!important;box-shadow:none!important;min-height:0;text-transform:none;letter-spacing:0}.rli{all:unset;box-sizing:border-box;cursor:pointer;display:flex;align-items:center;gap:10px;width:100%;padding:6px 10px;border-radius:10px;font-size:13px;color:#344054;transition:background .25s}
.ax .rli{background:transparent!important}.ax .rli:hover,.ax .rli:focus-visible{background:#F6F4EE!important}.rli i{width:8px;height:8px;border-radius:50%;flex:none}
.rli b{margin-left:auto;font:500 14px Jost,Poppins,sans-serif;color:#002D58}
.ax .rli.on{background:linear-gradient(90deg,rgba(241,180,52,.22),rgba(241,180,52,.04))!important}.rli.on span{font-weight:600;color:#002D58}
.ax-p{min-width:0;max-height:720px;overflow:auto;opacity:0;transform:translateX(24px);transition:opacity .4s .12s,transform .5s cubic-bezier(.2,.7,.2,1),height .35s cubic-bezier(.2,.7,.2,1)}
.ax.open .ax-p{opacity:1;transform:none}
.ax-pi{transition:opacity .18s,transform .18s}.ax-pi.fade{opacity:0;transform:translateY(6px)}
.apn{display:none}.apn.on{display:block}
.apn-h{font:300 28px/1.15 Jost,Poppins,sans-serif;color:#002D58;margin:0}.apn-h b{font-weight:300}
.apn-m{display:flex;gap:20px;margin:8px 0 14px;font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:#8A94A6}
.apn-m b{font:500 14px Jost,Poppins,sans-serif;letter-spacing:0;color:#002D58;margin-right:5px}
.ax .apn h4{text-transform:uppercase;font:500 11px Poppins,sans-serif;letter-spacing:.18em;text-transform:uppercase;color:#8A94A6;margin:18px 0 4px}
.fx{display:grid;grid-template-columns:10px minmax(0,1fr) auto;gap:12px;align-items:start;padding:10px 0;border-top:1px solid #F0EDE6}
.fx>i{width:8px;height:8px;border-radius:50%;margin-top:7px}.fx b{font-weight:500;font-size:13.5px;color:#1d2939}
.fx p{margin:2px 0 0;font-size:12.5px;color:#667084}.fx-do{margin-top:4px;font-size:12.5px;color:#0066B3}.fx-do:before{content:"→ "}
.fx em{font-style:normal;font-size:10.5px;letter-spacing:.12em;text-transform:uppercase;color:#8A94A6;padding-top:3px}
.oks{display:flex;flex-wrap:wrap;gap:6px}.oks span{font-size:12px;color:#475467;background:#F4F6FA;border-radius:999px;padding:4px 10px}
.qwin{display:inline-block;margin-left:8px;font-size:10.5px;font-weight:500;padding:1px 8px;border-radius:999px;background:#FFF4D6;color:#7A5200;vertical-align:1px}
.rlegend{display:flex;gap:16px;flex-wrap:wrap;font-size:12.5px;color:#667084;margin:0 0 16px}
.rwarn{display:flex;gap:12px;align-items:flex-start;background:#F6ECF4;color:#5E1F56;border-radius:14px;padding:14px 18px;margin:0 0 18px;font-size:13.5px}
.rwarn b{display:block;color:#8A2E7E;font-size:14.5px}
.rwarn--amber{background:#FFF6E0;color:#6B4E00}.rwarn--amber b{color:#8A5A00}
@media (max-width:900px){.ohero .otop{grid-template-columns:1fr}.hplan{grid-template-columns:1fr}.hst{padding:12px 0;border:0}
  .ax.open{grid-template-columns:minmax(0,1fr)}.ax.open .ax-l{display:none}}
@media (prefers-reduced-motion:reduce){.ax,.ax *{transition:none!important}}
@media print{.apn{display:block!important;margin-bottom:18px}.ax-l,.ax-x{display:none}.ax-p{opacity:1;transform:none;max-height:none}}
.todo{background:#fff;border-radius:18px;padding:18px 22px;margin:0 0 22px;
  box-shadow:0 1px 2px rgba(16,24,40,.05),0 8px 24px -8px rgba(16,24,40,.12)}
.todo-h{display:flex;align-items:center;gap:10px;margin-bottom:6px}
.todo-h b{font-size:16px;color:#0b2545}
.todo .int{font-size:11px;font-weight:600;padding:2px 9px;border-radius:999px;background:#eef2f7;color:#667084}
.tsec{border-top:1px solid #eef1f5}
.tsec--flat{padding:12px 0;font-size:13.5px;color:#475467}
.tsec summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:10px;padding:12px 2px;font-size:14px}
.tsec summary::-webkit-details-marker{display:none}
.tsec summary i{width:8px;height:8px;border-radius:50%;flex:none}
.tsec summary b{font-weight:600;color:#1d2939}
.tsec summary:after{content:"";margin-left:auto;width:8px;height:8px;border-right:2px solid #98a2b3;border-bottom:2px solid #98a2b3;transform:rotate(-45deg);transition:transform .2s}
.tsec[open] summary:after{transform:rotate(45deg)}
.tbody{padding:0 0 14px 18px;font-size:13.5px;color:#475467}
.tbody ul{list-style:none;margin:4px 0 0!important;padding:0}
.tbody li{display:flex;gap:12px;align-items:baseline;padding:6px 0}
.tbody li .tn{min-width:34px;text-align:right;font-weight:600;color:#0b2545}
.tbody li.tmore{color:#98a2b3;padding-left:46px}
.tbody .btn{margin-top:6px}

:root{color-scheme:light dark}
*{box-sizing:border-box}
body{margin:0;background:var(--plane);color:var(--ink);
 font:15px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.viz-root{
 --plane:#f9f9f7; --surface:#fcfcfb; --ink:#0b0b0b; --ink2:#52514e; --muted:#898781;
 --line:#e6e5e1;
 --o1:#86b6ef; --o2:#3987e5; --o3:#256abf; --o4:#104281;
 --seq:#2a78d6; --track:#eceae6;
 --good:#0ca30c; --warning:#fab219; --serious:#ec835a; --critical:#d03b3b;
}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme=light])) .viz-root{
 --plane:#0d0d0d; --surface:#1a1a19; --ink:#fff; --ink2:#c3c2b7; --muted:#898781;
 --line:#2c2c2a;
 --o1:#b7d3f6; --o2:#6da7ec; --o3:#2a78d6; --o4:#184f95;
 --seq:#3987e5; --track:#262623;
}}
:root[data-theme=dark] .viz-root{
 --plane:#0d0d0d; --surface:#1a1a19; --ink:#fff; --ink2:#c3c2b7; --muted:#898781;
 --line:#2c2c2a; --o1:#b7d3f6; --o2:#6da7ec; --o3:#2a78d6; --o4:#184f95;
 --seq:#3987e5; --track:#262623;
}
.wrap{max-width:1080px;margin:0 auto;padding:40px 28px 80px}

/* ---- report tabs -------------------------------------------------------
   THE REPORT HAS ITS OWN STYLESHEET, which is why the tab strip arrived here
   as four bare underlined links running into each other. This page is not
   rendered by the app shell — it is a standalone document with its own CSS,
   by design, because it is also what gets saved and mailed around. So the
   strip's styles come with it rather than being inherited from a chrome this
   page does not have. Same shapes as the dashboard, so the two read as one
   product. */
.ctabs{display:flex;gap:2px;border-bottom:1px solid var(--line);
 margin:0 0 4px;flex-wrap:wrap}
.ctab{padding:8px 15px;font-size:13.5px;font-weight:500;color:var(--ink2);
 border:1px solid transparent;border-bottom:0;border-radius:8px 8px 0 0;
 position:relative;top:1px;text-decoration:none}
.ctab:hover{color:var(--seq);background:var(--surface);text-decoration:none}
.ctab.on{background:#fff;border-color:var(--line);color:var(--ink);
 font-weight:600}
.csibs{display:flex;gap:8px;flex-wrap:wrap;align-items:baseline;
 font-size:12.5px;color:var(--muted);margin:8px 0 22px}
.csibs > span{margin-right:2px}
.csibs a{color:var(--ink2);border:1px solid var(--line);border-radius:14px;
 padding:2px 10px;background:var(--surface);text-decoration:none}
.csibs a:hover{border-color:var(--seq);color:var(--seq);text-decoration:none}
.csibs .k{color:var(--muted)}
/* The build, top right, on this page too — a saved report that does not say
   which build made it is a bug report with no version number. */
.bstamp{position:fixed;top:10px;right:14px;z-index:50;
 font:11.5px ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--muted);
 background:var(--surface);border:1px solid var(--line);border-radius:12px;
 padding:2px 10px;opacity:.7}
.bstamp:hover{opacity:1}
@media print{.ctabs,.csibs,.bstamp{display:none}}
header{border-bottom:1px solid var(--line);padding-bottom:22px;margin-bottom:30px}
h1{font-size:25px;margin:0 0 6px;letter-spacing:-.02em}
.sub{color:var(--ink2);font-size:14px}
h1,h2,h3,h4,h5{font-family:Jost,Poppins,sans-serif}
h2{font-size:13px;text-transform:uppercase;letter-spacing:.09em;color:var(--muted);
 margin:40px 0 14px;font-weight:600}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th{text-align:left;font-weight:600;color:var(--muted);font-size:11.5px;
 text-transform:uppercase;letter-spacing:.07em;padding:0 10px 9px;border-bottom:1px solid var(--line)}
td{padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}
td.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.meter{position:relative;height:9px;background:var(--track);border-radius:5px;
 min-width:130px;overflow:hidden}
.meter>i{position:absolute;left:0;top:0;bottom:0;background:var(--seq);
 border-radius:0 4px 4px 0;display:block}
.sevbar{display:flex;height:26px;border-radius:6px;overflow:hidden;background:var(--track)}
.sevbar>span{display:block;border-right:2px solid var(--surface)}
.sevbar>span:last-child{border-right:0}
.legend{display:flex;gap:16px;flex-wrap:wrap;margin-top:10px;font-size:12.5px;color:var(--ink2)}
.legend i{width:11px;height:11px;border-radius:3px;display:inline-block;margin-right:6px;
 vertical-align:-1px}
.chip{display:inline-flex;align-items:center;gap:5px;font-size:11.5px;font-weight:600;
 padding:2px 8px;border-radius:20px;border:1px solid var(--line);white-space:nowrap}
.chip b{width:7px;height:7px;border-radius:50%;display:inline-block}
.ev{color:var(--ink2);font-size:13px}
.rec{color:var(--muted);font-size:12.5px;margin-top:3px;font-style:italic}
code{font:12px ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--ink2)}
/* plain-English definition cards — jargon defined where the reader meets it */
/* definition bubbles — soft, rounded, and sitting beside the finding that
   used the word, the way a Confluence info panel does */
.bubble{background:#eef4fd;border:1px solid #cfe0f8;border-radius:16px;
 padding:11px 16px;margin:10px 0;font-size:13px;color:var(--ink2);
 display:flex;gap:10px;align-items:flex-start;line-height:1.5}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme=light])) .bubble{
 background:#152436;border-color:#24405e}}
.bubble .bi{font-size:17px;line-height:1.25;flex:none}
.bubble b{color:var(--ink)}
.vbox{margin:7px 0 0;display:grid;grid-template-columns:auto 1fr;gap:3px 12px;
 font-size:12.5px;align-items:baseline}
.vk{color:var(--muted);white-space:nowrap}
.vv{color:var(--ink2);word-break:break-word}
.vc{display:inline-block;background:var(--track);border-radius:4px;
 padding:1px 6px;margin:0 4px 3px 0;font-size:11.5px;word-break:break-all;
 max-width:100%}
.vlist{grid-column:1/-1;margin:2px 0 0 16px;padding:0;color:var(--ink2)}
.vlist li{margin-bottom:5px}
.note{background:var(--surface);border:1px solid var(--line);border-left:3px solid var(--seq);
 border-radius:8px;padding:14px 18px;font-size:13.5px;color:var(--ink2);margin:14px 0}
"""

# See pdf_report.STATUS_LABEL: the status column states a verdict, and two of
# its values answered a different question. Display only — the stored values are
# unchanged, because `Info` is load-bearing in the scoring code.
STATUS_LABEL = {"Info": "Reference", "Manual": "In review"}


def status_word(status: str) -> str:
    return STATUS_LABEL.get(status, status)


STATUS_COLOR = {"Pass": "var(--good)", "Warning": "var(--warning)",
                "Fail": "var(--critical)", "Not Implemented": "var(--serious)",
                "Need Access": "var(--muted)", "N/A": "var(--muted)",
                "Info": "var(--ink2)"}
SEV_RAMP = {"Critical": "var(--o4)", "High": "var(--o3)",
            "Medium": "var(--o2)", "Low": "var(--o1)", "Opportunity": "var(--track)"}


# ---------------------------------------------------------------- judged rows
#
# A lightbulb next to the rows the judgment layer produced.
#
# WHY IT SAYS WHAT IT SAYS. These rows are read and assessed rather than
# measured — a crawler can count H1 tags, but "does this page answer the query
# it ranks for" is a reading, and a reading can be wrong in ways a count cannot.
# The team needs to know which rows to check hardest before a report goes out.
#
# The legend therefore reads "Judged by review rather than measured", which is
# true, is useful to a client, and does not advertise the mechanism. A client
# seeing it learns something worth knowing: this row is a qualitative
# assessment, not a hard number. Our team seeing it knows exactly which rows to
# reread. One mark, two audiences, no dishonesty in either direction.
LAMP = ("<svg viewBox='0 0 24 24' width='13' height='13' aria-hidden='true' "
        "style='vertical-align:-2px;margin-left:5px' fill='none' "
        "stroke='#F1B434' stroke-width='2' stroke-linecap='round' "
        "stroke-linejoin='round'>"
        "<path d='M9 18h6M10 22h4'/>"
        "<path d='M12 2a7 7 0 0 0-4 12.7V18h8v-3.3A7 7 0 0 0 12 2z'/></svg>")

JUDGED_NOTE = "Judged by review rather than measured."


def judged_ids() -> set:
    """
    Checkpoint IDs the judgment layer owns.

    Imported defensively for the same reason `access.vendor_ids` is: this module
    renders reports in the API process, and a failed import must cost us a
    lightbulb, never the document.
    """
    try:
        from .judgment import CHECKPOINT_IDS
        return set(CHECKPOINT_IDS)
    except Exception:  # noqa: BLE001
        return set()


_JUDGED: set | None = None


def is_judged(cid: str) -> bool:
    global _JUDGED
    if _JUDGED is None:
        _JUDGED = judged_ids()
    return cid in _JUDGED


def _lamp(cid: str, status: str = "") -> str:
    """The mark, but only on rows that actually carry a judgment."""
    # An unanswered row was never judged — it is waiting on a key. Marking it
    # would send a reviewer to reread an empty cell.
    if status in ("Need Access", "N/A") or not is_judged(cid):
        return ""
    return f"<span title='{JUDGED_NOTE}'>{LAMP}</span>"


# What a "Manual" row says in the What-we-found column.
#
# It said nothing at all. The reasoning was that the pill already reads Manual
# and repeating one sentence down twelve rows is wallpaper — but an empty cell
# in a column headed "What we found" does not read as "handled by hand", it
# reads as "nobody did this", which is the opposite of true and the worst thing
# a paid deliverable can imply about itself.
#
# Short and per-section is the compromise: four to eight words, specific enough
# to be information rather than boilerplate, brief enough that a column of them
# scans as a status rather than as prose.
MANUAL_NOTE = {
    "SEC": "Confirmed with an external TLS scanner.",
    "TECH": "Confirmed in Search Console during the engagement.",
    "PERF": "Read from the DevTools waterfall on the slowest templates.",
    "HTML": "Run through the W3C validator and an accessibility checker.",
    "CANON": "Checked against pagination and any AMP variants.",
    "ANA": "Confirmed firing in GA4 DebugView on a real session.",
    "URL": "Checked in the page source.",
    "INTL": "Checked against the countries they actually sell to.",
    "ONP": "Checked on the priority templates.",
    "GEO": "Recorded by the AI visibility monitor.",
    "GSC": "Read from Search Console during the engagement.",
}
MANUAL_DEFAULT = "Reviewed by hand during the engagement."


def manual_note(prefix: str) -> str:
    return MANUAL_NOTE.get(prefix, MANUAL_DEFAULT)


def _bubbles(text, seen, limit=2):
    """Definition bubbles for jargon in `text` not yet defined. Mutates `seen`."""
    from .glossary import terms_used, entry
    out = []
    for key in terms_used(text, limit=99):
        if key in seen or len(out) >= limit:
            continue
        seen.add(key)
        g = entry(key, medium="html")
        out.append(f"<div class='bubble'><span class='bi' aria-hidden='true'>"
                   f"{g['icon']}</span><div><b>{e(g['name'])}</b> — "
                   f"{e(g['definition'])}</div></div>")
    return out


# ---- the evidence that was being collected and thrown away ------------------
#
# Every finding carries a `value` dict — the vendors that fired, the request
# URLs, the Consent Mode defaults, the failing state requirements with their
# statute context, the container ids. The collectors fill it, the database
# stores it, the API returns it, and until this build NOTHING RENDERED IT.
# Grepping report.py, pdf_report.py, ui.py and summarize.py for "value" found
# nothing at all.
#
# So the reader got one `evidence` sentence per row — "3 trackers fired before
# any consent interaction: Meta, GA4, TikTok" — while the eight example request
# URLs proving it sat in the database unread. That is the difference between a
# claim and evidence, and it is the whole reason someone opens a detail row.
#
# Deliberately narrow: a value dict can hold anything, so this renders the
# shapes it recognizes and skips the rest rather than dumping JSON at a client.
_VALUE_LABELS = {
    "vendors": "Vendors", "examples": "Requests", "defaults": "Consent Mode",
    "failures": "Failing requirements", "states": "States checked",
    "containers": "Containers", "gtag_ids": "gtag ids", "evidence": "Matched on",
    "notes": "Notes", "by_source": "Where they load from",
    "cmps": "Platforms", "link_text": "Link text",
}
_VALUE_SKIP = {"pre_consent", "informational", "count", "checks", "failing",
               "visible", "universal_only", "notice_only", "gtag_only",
               "event", "gtm_event"}


def _value_block(val: dict) -> str:
    """Render the structured evidence under a finding, or nothing."""
    if not isinstance(val, dict) or not val:
        return ""
    rows = []
    for key, label in _VALUE_LABELS.items():
        v = val.get(key)
        if not v or key in _VALUE_SKIP:
            continue
        if key == "failures":
            # The one shape worth its own treatment: state, requirement, and
            # the scanner's own explanation of why it applies.
            items = "".join(
                f"<li><b>{e(x.get('state'))} &middot; {e(x.get('check'))}</b>"
                + (f"<div class='rec' style='font-style:normal'>"
                   f"{e(' '.join(str(x.get('detail')).split())[:400])}</div>"
                   if x.get("detail") else "") + "</li>"
                for x in v[:12] if isinstance(x, dict))
            rows.append(f"<div class='vk'>{label}</div>"
                        f"<ul class='vlist'>{items}</ul>")
            continue
        if key == "by_source":
            human = {"page": "hardcoded in the page template",
                     "runtime": "injected by Tag Manager",
                     "unknown": "source not determined"}
            body = "; ".join(f"{', '.join(vv)} &mdash; {human.get(k, k)}"
                             for k, vv in v.items() if vv)
            rows.append(f"<div class='vk'>{label}</div><div class='vv'>{body}</div>")
            continue
        if isinstance(v, dict):
            body = ", ".join(f"{e(k)}: {e(x)}" for k, x in list(v.items())[:10])
        elif isinstance(v, (list, tuple)):
            body = "".join(f"<code class='vc'>{e(x)}</code>" for x in v[:8]
                           if x) or ""
            if len(v) > 8:
                body += f"<span class='vv'> +{len(v) - 8} more</span>"
        else:
            body = e(v)
        if body:
            rows.append(f"<div class='vk'>{label}</div><div class='vv'>{body}</div>")
    return f"<div class='vbox'>{''.join(rows)}</div>" if rows else ""


def _brand_head() -> str:
    """Icon tags, inlined so they do not depend on a static route."""
    try:
        from app.brand import HEAD_TAGS
        return HEAD_TAGS
    except Exception:
        return "<meta name='theme-color' content='#002D58'>"


def _listy(items) -> str:
    """a, b and c - so a list of areas reads as a sentence, not a column."""
    items = [str(i) for i in items if i]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def _same_day(a, b) -> bool:
    try:
        import datetime as _dt
        return (_dt.date.fromtimestamp(float(a))
                == _dt.date.fromtimestamp(float(b)))
    except (TypeError, ValueError, OSError):
        return False


def _stamp(ts, with_time: bool) -> str:
    """A date, or a date and time when the date alone would be ambiguous."""
    try:
        import datetime as _dt
        d = _dt.datetime.fromtimestamp(float(ts))
        # US format, matching every other date in the deliverable. ISO reads
        # as a log line, which is what the block this replaced looked like.
        return d.strftime("%m/%d/%Y %I:%M %p" if with_time else "%m/%d/%Y")
    except (TypeError, ValueError, OSError):
        return str(ts)[:16]


def _now() -> float:
    import time as _t
    return _t.time()


def _fmt_when(ts) -> str:
    """A stored epoch or ISO string as a plain date. Local to this module:
    app/ui has its own, and the report must not import the web layer."""
    try:
        import datetime as _dt
        return _dt.date.fromtimestamp(float(ts)).isoformat()
    except (TypeError, ValueError, OSError):
        return str(ts)[:10]


def _todo_panel(findings: dict, catalog: dict, meta: dict | None = None) -> list:
    """
    "Action needed" — what is unfinished, and crucially WHOSE MOVE IT IS.

    Ordered by what you can actually do about it: a variable we forgot takes a
    minute, a client grant takes an email, and manual review takes an
    afternoon and needs no decision at all. The last group is the largest and
    the least urgent, so it is collapsed — a wall of 55 checkpoint IDs above
    the one line that says "set two environment variables" buries the only
    thing that matters.
    """
    from engine.access import buckets
    from collections import Counter, defaultdict

    b = buckets(findings, catalog)
    _ex = ((meta or {}).get("extras") or {})
    stale = _ex.get("stale_crawl")
    # Answers taken from an earlier run belong in this panel for the same
    # reason a stale crawl does: they are why a run looks different from the
    # last one, and this is the only place anyone would look for that reason.
    carried = _ex.get("carried_forward") or {}
    # A reused crawl too old for the current checks is worth saying even when
    # nothing else is outstanding — it is the reason a run looks thinner than
    # the last one, and the only place anyone would look for that reason.
    if not (b["client"] or b["vendor"] or b["manual"] or stale
            or carried.get("count") or _ex.get("screenshot_note")):
        return []

    def reasons(ids):
        """
        Group by reason, and carry the DIAGNOSTIC with it.

        A row whose parser missed says "the domain_pages endpoint answered but
        not in the shape we read" — true, and useless on its own. The field
        names the endpoint actually returned are already recorded in the
        finding's recommendation, and they were the one thing needed to fix it.
        Leaving them in a log file meant every round of this cost a deploy and
        a rerun to see them.
        """
        from engine.access import owner
        c, detail, longest = Counter(), {}, {}
        # WHICH CHECKS. THE ONE THING THE PANEL NEVER SAID.
        #
        # "2 - Search Console produced no result for this run" is a count and
        # a subsystem, and the reader's next question is always the same one:
        # WHICH two? Without the ids there is nothing to look up, nothing to
        # grep the appendix for, and no way to tell a real regression from the
        # same two rows that have been unanswerable for a month. The ids cost
        # a few characters and turn every bullet into something checkable.
        who = {}
        for cid in ids:
            f = findings.get(cid) or {}
            # A checkpoint with NO finding has no evidence to quote, and the
            # placeholder said so: "Not run." six times over. True, unhelpful,
            # and identical for six different failures. Name the subsystem
            # instead — that is the sentence someone can act on.
            own = owner(cid)
            fallback = (f"{own} produced no result for this run"
                        if own else "no check produced a result")
            # GROUP ON A SHORT KEY, DISPLAY THE WHOLE THING.
            #
            # This truncated to 110 characters for both jobs at once, and the
            # diagnosis is at the END of the sentence — so the moment the
            # scanner started reporting WHY the browser failed, the panel cut
            # it off mid-clause and printed the identical unhelpful line it
            # had printed for three builds. It looked like nothing had been
            # fixed. Everything had been fixed except the last 40 characters
            # of the string, which were the only ones that mattered.
            full = " ".join(str(f.get("evidence") or fallback).split())
            ev = full[:110]
            c[ev] += 1
            longest[ev] = max(longest.get(ev, ""), full, key=len)
            who.setdefault(ev, []).append(cid)
            rec = " ".join(str(f.get("recommendation") or "").split())
            if rec and ev not in detail:
                # NOT TRUNCATED, for the same reason the evidence is not.
                # The fix line now carries provider messages verbatim, and a
                # 180-character cut lands mid-sentence on exactly the clause
                # that says what to change. Three separate caps in this file
                # have each removed the end of the only useful sentence.
                detail[ev] = rec
        return [(longest.get(why, why), n, detail.get(why, ""),
                 sorted(who.get(why, []))) for why, n in c.most_common()]

    def bullets(rows, limit=6, fix=True):
        """
        Render grouped reasons, and NEVER drop one silently.

        `reasons()` used to end in `most_common(4)` and the caller printed the
        heading count from the full list — so a panel headed "Ours to fix · 7"
        rendered four bullets and threw three away with nothing on screen
        saying so. A reader counting the bullets against the heading either
        distrusts the number or, worse, does not notice.

        The cap is still right: this is a summary and a wall of forty distinct
        one-off reasons is not one. What was wrong is that it was silent.
        """
        shown, rest = rows[:limit], rows[limit:]

        def _tip(cids, f_):
            """The checkpoints behind the count (and the fix), on hover."""
            ids = ", ".join(cids[:8]) + (f" and {len(cids) - 8} more" if len(cids) > 8 else "")
            return " · ".join(x for x in (ids, f_ if fix else "") if x)


        out = "".join(
            f"<li data-tip='{e(_tip(cids, f_))}'><b class='tn'>{n}</b>"
            f"<span>{e(_plain(why))}</span></li>"
            for why, n, f_, cids in shown)
        if rest:
            out += (f"<li class='tmore'>and {len(rest)} more "
                    f"{'reason' if len(rest) == 1 else 'reasons'} covering "
                    f"{sum(n for _w, n, _f, _c in rest)} "
                    f"{'checkpoint' if sum(n for _w, n, _f, _c in rest) == 1 else 'checkpoints'}"
                    f". All in the findings table below.</li>")
        return out

    out = ["<div class='todo'>"
           # NOT "Action needed before this goes out". That headline sat above
           # a group whose own text says "nothing to configure, nothing
           # blocking this report", and the contradiction is what made the
           # whole panel hard to read: it demanded action and then listed
           # things that need none.
           # Internal only: none of this appears in the client PDF.
           "<div class='todo-h'><b>Before it goes to the client</b>"
           "<span class='int' data-tip='Not in the client PDF'>Internal</span></div>"]

    # SPLIT OFF THE PHASES NOBODY ASKED FOR — before counting anything.
    #
    # Consent and AI visibility are opt-in checkboxes, and most runs leave them
    # off deliberately: one drives a browser, the other pays several platforms
    # per question. With both unticked, fifteen rows produced no findings and
    # got printed as fifteen defects under "a credential we have not set".
    # Nothing was broken. That is the analyst-list mistake again — a list that
    # fills with no-action items is a list people stop reading, and the one
    # real failure hiding in the fifteen goes with it.
    from engine.access import unrequested
    skipped, vendor = unrequested(
        b["vendor"], ((meta or {}).get("extras") or {}).get("phases_run"))

    # A PERMANENT BOUNDARY IS NOT A FIX LIST ITEM.
    #
    # Eight rows sat under "a credential we have not set, or a call we have
    # not written": Index Coverage, Core Web Vitals and the rest that Google
    # publishes in the Search Console UI and exposes through no API. There is
    # no credential and no call. They will be there on every run forever, and
    # a permanent entry on a to-do list is how the whole list stops being
    # read — the same failure as the analyst section and the unticked phases.
    #
    # They still belong in the document, because someone has to know the
    # number came from a person opening a browser. They just do not belong
    # under a heading that promises they will go away.
    _NO_API = {"gsc_ui_only", "ga4_admin_only"}
    boundary = [c for c in vendor
                if (findings.get(c) or {}).get("source") in _NO_API]
    vendor = [c for c in vendor if c not in set(boundary)]

    # A PLATFORM WE DO NOT SUBSCRIBE TO IS NOT AN ACTION ITEM.
    #
    # Three rows — ChatGPT, Perplexity, Copilot — sat under "a credential we
    # have not set". True, and never going to change: there is no intention to
    # set one, and Microsoft publishes no consumer Copilot API to set it for.
    # They would be on that list on every run forever, which is exactly how the
    # analyst section and the unticked phases each broke the list before them.
    #
    # NOT SILENT. The checkpoint still renders in the body of the report saying
    # it was not measured and why — a graceful degradation needs something loud
    # somewhere else, or it is just a silent failure with good manners. What
    # changes is only that it stops claiming to be work. A platform we DO hold
    # a key for that fails keeps its old source and stays on the fix list,
    # which is the case that actually needs someone.
    # Same argument for two more: a consent row that cannot be measured
    # BECAUSE there is no consent platform is not a second finding — it is
    # CONS-01 restated, and CONS-01 is already on the report. And a check that
    # does not apply to the states this client sells in is an answer, not an
    # omission: Global Privacy Control is not law in Tennessee, so skipping it
    # for a Knoxville firm is the scan being right.
    _NOT_WORK = {"ai_platform_absent", "consent_no_cmp",
                 "consent_not_applicable"}
    vendor = [c for c in vendor
              if (findings.get(c) or {}).get("source") not in _NOT_WORK]

    # AND A PAGE WITH NOTHING ON IT IS NOT A MISSING CREDENTIAL EITHER.
    #
    # The row said "This page carried no readable text for this check" and sat
    # under a heading reading "A credential we have not set, or a call we have
    # not written". Both sentences were on screen at once and they contradict
    # each other - which is the same fault as the platform rows above, one
    # bucket further along: a list headed "ours to fix" that fills with things
    # that are not that stops being read.
    #
    # It IS still ours to look at, so it keeps a group of its own rather than
    # disappearing, with the fix line the finding already carries.
    _NO_TEXT = {"page_unreadable", "no_material"}
    unreadable = [c for c in vendor
                  if (findings.get(c) or {}).get("source") in _NO_TEXT]
    vendor = [c for c in vendor if c not in set(unreadable)]

    # THE ONE FAILURE HERE THAT HAS A BUTTON.
    #
    # Nine rows are one HTTP call. PageSpeed Insights refuses our host often
    # enough to take out the whole Performance section in a single go, and the
    # reader is then looking at nine bullets whose only fix is to run the audit
    # again and hope the pool is less busy. The operator's browser reaches the
    # same endpoint on an IP Google is not throttling, so the fix is a click.
    #
    # OFFERED WHEN THE ROWS ARE CARRIED, TOO. Those nine now carry forward
    # from the last run that got a number rather than overwriting it with a
    # gap — which is right, and which also means they leave the "ours to fix"
    # list entirely. A month-old LCP with no way to refresh it is a quieter
    # version of the same problem, so the button follows the rows.
    from engine.checks.perf import PSI_CHECK_IDS
    _aid = (meta or {}).get("audit_id") or ""
    _url = (meta or {}).get("url") or ""
    _psi_out = [c for c in vendor if c in set(PSI_CHECK_IDS)]
    _psi_old = [c for c in PSI_CHECK_IDS
                if ((findings.get(c) or {}).get("value") or {}).get("carried_at")
                and c not in set(_psi_out)]
    _stale = _psi_out + _psi_old
    _btn = ""
    if _stale and _aid:
        _btn = (
            f"<div id='vici-fix' style='margin-top:11px'"
            f" data-audit-id='{e(_aid)}' data-target='{e(_url)}'>"
            f"<button id='vici-fix-go' type='button' class='btn ghost'>"
            f"{'Run' if _psi_out else 'Refresh'} the speed test in my browser"
            f"</button>"
            # Same Google endpoint, from the user's IP instead of the server's.
            f"<span id='vici-fix-note' class='sm' "
            f"style='color:var(--muted);margin-left:10px'>"
            f"Needs the Site Scanner extension. "
            f"<a href='/extension.zip' download='site-scanner.zip'>Get it</a></span></div>")

    # THE COVERAGE GAP GETS A BUTTON TOO.
    #
    # Four checkpoints say "this check needs full-site coverage, but only 1 of
    # 9 known URLs were crawled" and then "re-run with max_pages >= 9". True,
    # actionable, and it still left the reader to open the form, remember the
    # number and type it in. Every other fixable thing in this panel now has a
    # control; this is the last one that did not.
    _cov = [(c, ((findings.get(c) or {}).get("value") or {}).get("needs_pages"))
            for c in (vendor + list(b["manual"]))
            if ((findings.get(c) or {}).get("value") or {}).get("needs_pages")]
    _cov_btn = ""
    if _cov and _aid:
        _need = max(int(n) for _c, n in _cov)
        _cov_btn = (
            f"<form method='post' action='/audits/{e(_aid)}/rerun' "
            f"style='margin-top:11px;display:flex;align-items:center;gap:10px;"
            f"flex-wrap:wrap'>"
            f"<input type='hidden' name='max_pages' value='{_need}'>"
            # A new run at the coverage these checks need; stored pages are
            # not reused, since a bigger crawl is the point.
            f"<button class='btn ghost' type='submit'>Scan {_need} pages instead</button>"
            f"</form>")

    if vendor:
        items = bullets(reasons(vendor))
        out.append(
            f"<div style='margin-top:12px'>"
            f"<b style='color:var(--critical)'>Ours to fix &middot; "
            f"{len(vendor)}</b>"
            f"<div class='sm' style='color:var(--ink2);margin-top:2px'>"
            f"A credential we have not set, or a call we have not written. "
            f"Nothing to ask anyone for.</div>"
            f"<ul style='margin:6px 0 0 18px'>{items}</ul>"
            + (_btn if _psi_out else "")
            + (_cov_btn if any(c in vendor for c, _n in _cov) else "")
            + "</div>")
    # AN ACTION YOU HAVE TO GO LOOKING FOR IS NOT AN OFFER.
    #
    # The consent capture button lives on the consent page, so the only way to
    # learn there was something left to test was to click into a sub-page and
    # read it. This panel is where somebody checks what a run still owes, so
    # anything actionable has to be reachable FROM here — every other fixable
    # thing in this list already is.
    _con = _ex.get("consent") or {}
    _con_gap = ""
    if _aid and _con.get("has_detail"):
        _why = ("it ran without a browser, so the banner, Consent Mode and "
                "everything that fired before consent were never tested"
                if _con.get("mode") != "full" else "")
        if _why:
            _con_gap = (
                f"<div style='margin-top:12px'>"
                f"<b style='color:var(--ink2)'>The consent scan has more to "
                f"give</b>"
                f"<div class='sm' style='color:var(--ink2);margin-top:2px'>"
                f"On this run {_why}. It can be captured from your own "
                f"browser in about a minute.</div>"
                f"<p style='margin:9px 0 0'>"
                f"<a class='btn ghost' href='/audits/{e(_aid)}/consent'>"
                f"Open the consent scan</a></p></div>")

    if _con_gap:
        out.append(_con_gap)

    if _btn and not _psi_out:
        # Nothing is wrong, so this gets no heading and no color — it is an
        # offer, not a finding.
        out.append(
            f"<div style='margin-top:12px'>"
            f"<div class='sm' style='color:var(--ink2)'>"
            f"<b>Performance came from an earlier run.</b> PageSpeed would "
            f"not answer this host, so the last real measurement was kept "
            f"rather than replaced with a gap.</div>{_btn}</div>")

    # THE CARRIED-FORWARD GROUP AND THE "NOT MEASURED TODAY" GROUP HAVE
    # BEEN MERGED INTO ONE DATED LIST - see the end of this function.
    #
    # They were two blocks answering the same question from opposite ends:
    # one counted carried CHECKPOINTS and printed an audit id, the other
    # listed the two extras SECTIONS and printed a different audit id. The
    # reader had to assemble "which parts of this report are old" out of both.

    if unreadable:
        rows = bullets(reasons(unreadable))
        out.append(
            f"<div style='margin-top:12px'>"
            f"<b style='color:var(--ink2)'>Nothing on the page to read "
            f"&middot; {len(unreadable)}</b>"
            f"<div class='sm' style='color:var(--ink2);margin-top:2px'>"
            f"The check ran and found no text to judge - usually a page that "
            f"builds itself in the browser, or a kind of page this site does "
            f"not publish. Neither is a credential and neither is the "
            f"client's to fix.</div>"
            f"<ul style='margin:6px 0 0 18px'>{rows}</ul></div>")

    if boundary:
        rows = bullets(reasons(boundary), fix=False)
        out.append(
            f"<div style='margin-top:12px'>"
            f"<b style='color:var(--ink2)'>Google publishes no API for this "
            f"&middot; {len(boundary)}</b>"
            f"<div class='sm' style='color:var(--ink2);margin-top:2px'>"
            f"Read from the Search Console interface by hand, or skipped. "
            f"Nothing to configure and nothing that will change — this is a "
            f"limit of Google's API, not a gap in the run."
            f"</div><ul style='margin:6px 0 0 18px'>{rows}</ul>"
            # ONE BUTTON, NO COPYING.
            #
            # The extension can read these reports from a signed-in browser,
            # and it needs an audit id and a property to do it. Both are on
            # this page already. Asking someone to copy an id out of the URL
            # bar and a property string out of Search Console, into a popup in
            # another tab, is three chances to get it wrong before anything
            # has been measured.
            #
            # The button stays hidden until the extension's content script
            # marks the element present, so a browser without it sees the
            # honest instruction rather than a control that does nothing.
            # VISIBLE ALWAYS, WITH AN HONEST STATE.
            #
            # This shipped hidden until the extension's content script
            # revealed it, which is tidy and useless: someone told the button
            # exists, looking at a page with no button, has no way to tell a
            # missing extension from a broken build. The control is always
            # here now, and without the extension it says so and links to it.
            + (f"<div id='vici-console' style='margin-top:11px'"
               f" data-audit-id='{e((meta or {}).get('audit_id') or '')}'"
               f" data-gsc-property="
               f"'{e((meta or {}).get('gsc_property') or '')}'>"
               f"<button id='vici-console-go' type='button' class='btn ghost'>"
               f"Get these from Search Console</button>"
               f"<span id='vici-console-note' class='sm' "
               f"style='color:var(--muted);margin-left:10px'>"
               f"Needs the Site Scanner extension. "
               f"<a href='/extension.zip' download='site-scanner.zip'>Get it</a></span></div>"
               if (meta or {}).get("audit_id") else "")
            + "</div>")

    # THE "NOT REQUESTED" GROUP HAS BEEN REMOVED.
    #
    # It listed the optional phases somebody had just chosen to switch off,
    # and told them to switch them on. That is the panel narrating a decision
    # the reader made thirty seconds earlier, and it is the third time a group
    # here has filled with items nobody can act on - the same failure as the
    # permanent boundary rows and the platforms we do not subscribe to. The
    # rows themselves still say "not measured" in the body of the report,
    # where a reader meets them; they no longer need a summary of their own.
    #
    # `skipped` is still computed above, because it is what keeps those rows
    # OUT of "ours to fix", which was the whole reason it exists.

    # ---- WHERE THIS REPORT'S DATA CAME FROM ----------------------------
    #
    # Every area of the report and the date its data was pulled. Areas
    # measured on this run say today; areas carried forward say when they
    # were really measured, and are marked.
    #
    # NO AUDIT IDS. Both of the blocks this replaces printed one, and nobody
    # has ever needed to type a run id into anything - a hex string beside
    # every row made the panel read like a log file rather than like an
    # answer to a question somebody asked.
    def _section_dates():
        """
        [(label, when, is_carried, answered_anything)] per area.

        "MEASURED" HAS TO MEAN A NUMBER CAME BACK.

        Having rows was the test, and every area has rows — so a run where
        PageSpeed refused every call still listed Performance & CWV under
        "Measured on this run", directly above nine bullets in the same panel
        saying it could not be measured. The panel contradicted itself on one
        screen, and the half a reader believes is the confident half.

        A section where nothing answered is not measured and it is not
        carried. It is attempted, and it gets said as that.
        """
        _run_at = (meta or {}).get("generated_at") or _now()
        by_prefix, answered = {}, {}
        for cid, f in (findings or {}).items():
            pref = str(cid).split("-")[0]
            val = f.get("value") if isinstance(f.get("value"), dict) else {}
            when = (val or {}).get("carried_at")
            if pref not in by_prefix:
                by_prefix[pref] = None
            answered[pref] = answered.get(pref, False) or (
                f.get("status") not in ("Need Access", None))
            if when:
                by_prefix[pref] = when
        rows = [(SECTION_NAMES.get(pref, pref), by_prefix[pref] or _run_at,
                 bool(by_prefix[pref]), answered.get(pref, False))
                for pref in ORDER if pref in by_prefix]
        for key, label in (("reputation", "Reputation"),
                           ("ai_visibility", "AI Search Visibility")):
            blob = _ex.get(key)
            if not isinstance(blob, dict) or not blob:
                continue
            at = blob.get("carried_at")
            rows.append((label, at or _run_at, bool(at), True))
        return rows

    _fresh_rows = _section_dates()
    if _fresh_rows:
        # ---- CONDENSED, AND THE DATE ONLY WHERE IT DIFFERS ----------------
        #
        # The first version printed nineteen table rows, every one of them the
        # same date, most of them tagged "carried forward" - so it filled half
        # a screen to say something that fits on two lines, and the tag looked
        # wrong: if the carried run was ALSO today, what does carried mean?
        #
        # It means the data was measured by a different run. That is a real
        # distinction and it does not stop being real when both runs happen on
        # the same day - but it is not worth a row each. So: two sentences,
        # areas named inline, and the date shown ONLY on the carried group,
        # where it is the thing being reported. When a carried date matches
        # this run's date the time is added, because "carried from today" with
        # no clock reads as a contradiction.
        _run_at = (meta or {}).get("generated_at") or _now()
        _today = _stamp(_run_at, False)
        _fresh = [l for l, _w, c, ok in _fresh_rows if not c and ok]
        _empty = [l for l, _w, c, ok in _fresh_rows if not c and not ok]
        _stale_rows = [(l, w) for l, w, c, _ok in _fresh_rows if c]
        _bits = []
        if _fresh:
            _bits.append(
                f"<b>Measured on this run</b> ({e(_today)}): "
                f"{e(_listy([_l for _l in _fresh]))}.")
        if _empty:
            # Named separately rather than dropped. An area that vanishes from
            # this list looks like an area nobody thought to run, and the whole
            # point of the sentence is to account for every section in the
            # report.
            _bits.append(
                f"<b>Attempted, nothing came back</b> ({e(_today)}): "
                f"{e(_listy(_empty))} &mdash; every row in "
                f"{'those areas is' if len(_empty) != 1 else 'that area is'} "
                f"in the list above.")
        if _stale_rows:
            # Group by the date they came from - usually one date, sometimes
            # two, never nineteen.
            _by = {}
            for _l, _w in _stale_rows:
                _by.setdefault(_stamp(_w, _same_day(_w, _run_at)), []).append(_l)
            for _when_s, _labels in sorted(_by.items()):
                _bits.append(
                    f"<b>Carried from an earlier run</b> ({e(_when_s)}): "
                    f"{e(_listy(_labels))}.")
        out.append(
            f"<div style='margin-top:12px'>"
            f"<b style='color:var(--ink2)'>Data sources"
            f"</b>"
            f"<div class='sm' style='color:var(--ink2);margin-top:2px;"
            f"line-height:1.55'>" + " ".join(_bits)
            + ("<br/>Carried areas were measured by an earlier run of this "
               "site and are scored as measured. Re-tick that phase to "
               "refresh them." if _stale_rows else "")
            + "</div></div>")

    # NO EVIDENCE PICTURES, AND THE REASON.
    #
    # The client PDF omits an empty evidence section, which is right - nobody
    # wants a heading over nothing. But that omission was TOTAL: an audit came
    # back with no red-outline shots at all and there was no way, from any
    # screen, to tell whether the phase had been skipped, had failed, or had
    # simply found nothing worth outlining. The worker knows which; this is
    # where it gets said.
    _sn = ((meta or {}).get("extras") or {}).get("screenshot_note") or {}
    if _sn:
        out.append(
            f"<div style='margin-top:12px'>"
            f"<b style='color:var(--ink2)'>No evidence screenshots</b>"
            f"<div class='sm' style='color:var(--ink2);margin-top:2px'>"
            f"{e(_sn.get('why') or '')} Tried {_sn.get('tried', 0)} of "
            f"{_sn.get('candidates', 0)} candidate page(s)"
            + (f": {e(', '.join(_sn.get('unmarked') or []))}."
               if _sn.get("unmarked") else ".")
            + f" The homepage shot on page 2 is unaffected.</div></div>")

    if b["client"]:
        # NAMED, LIKE EVERY OTHER GROUP.
        #
        # This printed a bare count with a generic sentence, and when a row
        # MOVED into it - ANA-03, which had been misfiled under "ours to fix"
        # - the only visible change was the number going from 0 to 1. The
        # reasonable reaction was "why is there something that needs access
        # now?", and the panel had no answer on it anywhere. A group that can
        # gain members has to say which.
        out.append(
            f"<div style='margin-top:12px'>"
            f"<b style='color:var(--warning)'>Ask the client &middot; "
            f"{len(b['client'])}</b>"
            f"<div class='sm' style='color:var(--ink2);margin-top:2px'>"
            f"Search Console or Analytics rows we could not read. Ask them to "
            f"add the Vici login as a user on the property.</div>"
            f"<ul style='margin:6px 0 0 18px'>"
            + bullets(reasons(b["client"]), fix=False) + "</ul></div>")

    if b["manual"]:
        # WHAT AN ANALYST ACTUALLY DOES.
        #
        # "Reviewed by hand" answered the wrong question. Told three times that
        # nothing needed configuring, the next question was still "so what am I
        # supposed to do with these" — because a list of IDs is not a task. One
        # line per area, naming the actual work, turns the panel into something
        # an analyst can pick up.
        HOW = {
            # Search intent, keyword use and CTA quality used to live here. The
            # judgment layer now reads the priority pages and scores them, so
            # what is left in this bucket is the residue: response headers and
            # server settings that need a look rather than a reading.
            "ONP": "Confirm compression and server-side delivery settings on "
                   "the priority templates.",
            # Was: "open the Search Console links report by hand". Those three
            # rows are answered from the backlink index now, so nothing should
            # land in this bucket — and if something does, it needs a human
            # looking at it rather than a stale instruction.
            "GSC": "Confirm in Search Console; no API covers this view.",
            # Not hand work exactly — the monitor does the asking. But it is a
            # separate scheduled run, so from this audit's point of view
            # somebody still has to set it going.
            "GEO": "Start an AI visibility monitor run for this client; it asks "
                   "each AI tool and records whether the brand is cited.",
            "TECH": "Open the failing images, stylesheets and scripts and "
                    "confirm whether they are genuinely broken or merely slow.",
            "SEC": "Check subdomain TLS and HSTS with an external scanner.",
            "PERF": "Open DevTools on the two slowest templates and read the "
                    "waterfall for compression and minification.",
            "HTML": "Run the priority templates through the W3C validator.",
            "CANON": "Spot-check the canonical on a paginated series.",
            "ANA": "Confirm events fire in GA4 DebugView on a real session.",
            "URL": "Spot-check redirect behavior in a browser.",
            "INTL": "Confirm the declared targeting matches where they "
                    "actually sell — we can read the tags, not the intent.",
        }
        by_sec = defaultdict(list)
        for cid in b["manual"]:
            by_sec[(catalog.get(cid) or {}).get("prefix", "?")].append(cid)
        items = "".join(
            f"<li><b>{e(SECTION_NAMES.get(k, k))}</b> — {len(v)}. "
            f"{e(HOW.get(k, 'Judged by an analyst against the template.'))}"
            f"<div class='sm' style='color:var(--muted)'>"
            f"{e(', '.join(sorted(v)))}</div></li>"
            for k, v in sorted(by_sec.items(), key=lambda kv: -len(kv[1])))
        out.append(
            f"<div style='margin-top:12px'>"
            f"<b style='color:var(--seq)'>Analyst work list &middot; "
            f"{len(b['manual'])}</b>"
            f"<div class='sm' style='color:var(--ink2);margin-top:2px'>"
            f"<b>Every one of these needs a person.</b> Nothing with a working "
            f"automated check appears here — if a check exists and came back "
            f"empty, that is our failure and it is in the list above, not "
            f"yours. These are the checkpoints no tool answers at all. They are "
            f"already excluded from the score, so leaving them until the work "
            f"starts costs nothing. The task for each one is below."
            f"</div>"
            f"<details class='hist'><summary>Show the {len(b['manual'])} "
            f"checkpoints</summary>"
            f"<ul style='margin:6px 0 0 18px'>{items}</ul></details></div>")

    if stale:
        out.append(
            f"<div style='margin-top:12px'>"
            f"<b style='color:var(--warning)'>This run reused an older "
            f"crawl</b>"
            f"<div class='sm' style='color:var(--ink2);margin-top:2px'>"
            f"It came from <code>{e(stale.get('from'))}</code>, taken before "
            f"the crawler recorded the page footer, stylesheet URLs, "
            f"pagination links and meta refresh (schema "
            f"{e(stale.get('have'))} of {e(stale.get('want'))}). The checks "
            f"that read those fields are unanswered — re-run without "
            f"&lsquo;reuse the last crawl&rsquo; to fill them."
            f"</div></div>")

    # NO PANEL WHEN THERE IS NOTHING IN IT.
    #
    # This used to print the header and a "Nothing outstanding" line, on the
    # argument that silence looks like a render failure. It does not: it looks
    # like a clean run. What it actually produced was a box at the top of
    # every good report headed "Before this goes out", which trains the reader
    # to scroll past the one place we put things that need doing.
    #
    # `out` starts with the header alone, so anything longer than one element
    # means a section rendered and the panel has a reason to exist.
    if len(out) == 1:
        return []
    out = [out[0]] + [_fold(x) for x in out[1:]]
    out.append("</div>")
    return out



# Plain wording for the reasons that show up on almost every run. Display
# only: the full text (and the check ids) stay on hover.
_PLAIN = [
    (r"^Not assessed - no LLM credentials configured for the judgment layer\.?$", "AI review is off. No AI key on the server"),
    (r"^No backlink data provider is configured\.?$", "Backlink data isn't connected"),
    (r"^Search Console access not configured\.?$", "No Search Console access yet"),
    (r"^Google Analytics access not granted by the client\.?$", "No Google Analytics access yet"),
    (r"^the (.+?) produced no result for this run$", r"The \1 came back empty"),
    (r"^no check produced a result$", "Nothing came back"),
]


def _plain(why: str) -> str:
    t = _dashes(" ".join(str(why).split()))
    for pat, rep in _PLAIN:
        if re.match(pat, t, re.I):
            return re.sub(pat, rep, t, flags=re.I)
    return t[:1].upper() + t[1:]

_SEC = re.compile(r"^<div style='margin-top:12px'>\s*<b style='color:([^']*)'>(.*?)</b>"
                  r"\s*(<div class='sm' style='[^']*'>(?:(?!<div).)*?</div>)?(.*)</div>$", re.S)


def _fold(block: str) -> str:
    """
    One section of the internal panel as a quiet, collapsible row: title and
    count up top, the list inside. The explainer line under each title is
    dropped from the screen (kiri: state the fact, nothing technical).
    """
    m = _SEC.match(block.strip())
    if not m:
        return f"<div class='tsec tsec--flat'>{block}</div>"
    color, title, explain, rest = m.groups()
    # The explainer goes only where a list follows to carry the facts.
    tip = ""
    if explain and "<ul" not in rest:
        rest = explain + rest
    elif explain:
        # Dropped from the screen, kept on hover.
        tip = " data-tip='" + _h.escape(re.sub(r"<[^>]+>", "", _h.unescape(explain)).strip()) + "'"
    color = {"var(--ink2)": "var(--muted)"}.get(color, color)
    return (f"<details class='tsec'><summary{tip}><i style='background:{color}'></i>"
            f"<b>{title}</b></summary><div class='tbody'>{rest}</div></details>")


def render_html(meta, sc, findings, catalog, summary=None):
    st = Counter(f["status"] for f in findings.values())
    sev = Counter(f["severity"] for f in findings.values()
                  if f["status"] in {"Fail", "Not Implemented", "Warning"})
    o = sc["overall"]
    total_sev = sum(sev.values()) or 1

    P = [f"<!doctype html><html><head><meta charset='utf-8'>",
         "<meta name='viewport' content='width=device-width,initial-scale=1'>",
         _brand_head(),
         f"<title>SEO/GEO Audit - {e(meta['client'])}</title><style>{CSS}{HEAD_CSS}</style>",
         "</head><body class='viz-root'><div class='wrap'>",
         # A way back. This page is a dead end otherwise — the only routes off
         # it are the browser's back button and editing the URL, and after a
         # rerun the back button lands on a stale status page.
         "<div class='rpt-standalone' style='margin-bottom:18px'>"
         "<a href='/' style='display:inline-flex;align-items:center;gap:7px;"
         "font-size:13.5px;padding:7px 16px;border:1px solid var(--line);"
         "border-radius:20px;background:var(--surface);color:var(--ink2);"
         "text-decoration:none'>"
         "<svg viewBox='0 0 24 24' width='14' height='14' fill='none' "
         "stroke='currentColor' stroke-width='2' stroke-linecap='round' "
         "stroke-linejoin='round' aria-hidden='true'>"
         "<path d='M3 10.5 12 3l9 7.5'/><path d='M5 9.5V21h14V9.5'/></svg>"
         "Site Scanner</a></div>"]


    _svg = lambda d, c="s": (f"<svg class='{c}' viewBox='0 0 24 24' aria-hidden='true'>{d}</svg>")
    _I = {"warn": "<path d='M12 3 2 21h20z'/><path d='M12 10v4M12 17.5h.01'/>"}

    # Only a shortfall in PAGES warrants a document-level banner.
    if meta.get("truncated"):
        P.append(f"<div class='rwarn rwarn--amber'>{_svg(_I['warn'])}<div><b>Partial review</b>"
                 f"{e(meta['truncated'])}</div></div>")
    if meta.get("crawl_blocked"):
        P.append(f"<div class='rwarn'>{_svg(_I['warn'])}<div><b>Crawl blocked. Don't send this to a client.</b>"
                 f"{e(meta.get('crawl_note') or '')}</div></div>")

    from app import version as _ver
    P.append(f"<div class='bstamp rpt-standalone' title='Build that produced this report'>"
             f"{e(_ver.label())}</div>")

    # HEADER (kiri 1/2 "mad men elegant"): navy hero with the score ring. The
    # app puts its tab bar and other-runs menu on it at the <!--OHD--> marks.
    _sc = o["score"]
    _tofix = st["Fail"] + st["Not Implemented"]
    import math as _m
    _circ = 2 * _m.pi * 80
    _off = _circ * (1 - max(0.0, min(1.0, (_sc or 0) / 100.0)))
    _ring = ("<svg class='hring' viewBox='0 0 180 180' aria-hidden='true'><defs><linearGradient id='hgold' x1='0' y1='0' x2='1' y2='1'>"
             "<stop offset='0' stop-color='#F8D27A'/><stop offset='1' stop-color='#D99A1E'/></linearGradient></defs>"
             "<circle cx='90' cy='90' r='80' fill='none' stroke='rgba(255,255,255,.12)' stroke-width='6'/>"
             + (f"<circle class='oring' cx='90' cy='90' r='80' fill='none' stroke='url(#hgold)' stroke-width='6' "
                f"stroke-dasharray='{_circ:.1f}' stroke-dashoffset='{_off:.1f}' data-c='{_circ:.1f}' transform='rotate(-90 90 90)'/>"
                if _sc is not None else "")
             + f"<text x='90' y='90' text-anchor='middle' dominant-baseline='central' class='onum' "
               f"data-n='{_sc if _sc is not None else ''}'>{_sc if _sc is not None else '-'}</text></svg>")
    _host = re.sub(r"^https?://(www\.)?", "", str(meta.get("url") or "")).rstrip("/")
    _pc = meta["pages_crawled"]
    _md = lambda v: (lambda m_: f"{int(m_.group(2))}/{int(m_.group(3))}" if m_ else str(v or ""))(
        re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(v or "")))
    _meta = [f"<a href='{e(meta.get('url') or '')}' target='_blank' rel='noopener'>{e(_host)}</a>",
             e(_md(meta["generated"])), f"{_pc} page{'' if _pc == 1 else 's'}",
             f"{e(meta['coverage'])} checks"]
    _btns = ""
    if meta.get("pdf_url") and meta.get("can_polish"):
        _btns = (f"<span class='ract'><a class='btn ghost' href='{e(meta['pdf_url'])}?polish=1' target='_blank' "
                 f"rel='noopener' data-tip='Same PDF, wording polished by AI'>\u2728 Polished PDF</a></span>")
    _prev = meta.get("prev_score") or {}
    _d = (int(_sc) - int(_prev["score"])) if (_sc is not None and _prev.get("score") is not None) else None
    _delta = ("" if _d is None else
              f"<div class='hdelta'>{'▲ ' if _d > 0 else '▼ ' if _d < 0 else ''}"
              f"{abs(_d) if _d else 'Same'} since {e(_md(_prev.get('when')) or 'last run')}</div>")
    _nums = [(st["Pass"], "Passing"), (_tofix, "To fix"), (sev.get("Critical", 0), "Critical"),
             (st["Need Access"], "Need access")]
    P.append("<!--OHD--><div class='ohd'><div class='ocard ohero'><div class='otop'>" + _btns
             + "<div class='hero-l'><div class='hey'>SEO &amp; AI search audit</div>"
             + f"<div class='otop-n'>{e(meta['client'])}</div>"
             + f"<div class='otop-m'>{' · '.join(_meta)}</div>"
             + "<div class='hnums'>" + "".join(f"<div><b>{v}</b><span>{l}</span></div>" for v, l in _nums) + "</div></div>"
             + f"<div class='hero-r'>{_ring}<div class='hrate'>{e('Not scored' if _sc is None else o['rating'])}</div>{_delta}</div>"
             + "</div></div></div><!--/OHD-->")

    # Internal worklist, right under the header. Never in the client PDF.
    P.extend(_todo_panel(findings, catalog, meta))

    def _aslist(v):
        return [v] if isinstance(v, str) else list(v or [])

    _IC = {"risk": "<rect x='5' y='11' width='14' height='10' rx='1.5'/><path d='M8 11V7a4 4 0 0 1 7.5-2'/>",
           "opp": "<path d='M3 17l6-6 4 4 8-8'/><path d='M15 7h6v6'/>",
           "trend": "<circle cx='12' cy='12' r='9'/><path d='M12 7v5l3 2'/>",
           "key": "<circle cx='8' cy='15' r='4'/><path d='M11 12l9-9M17 6l3 3'/>"}
    _mk = lambda s: "#98a2b3" if s is None else "#8A2E7E" if s < 40 else "#F1B434" if s < 75 else "#0066B3"
    _scored = [(k, sc["sections"][k]) for k in ORDER
               if (sc["sections"].get(k) or {}).get("score") is not None]

    # THREE HEADLINES: biggest risk, biggest opportunity, trend.
    from .scoring import top_issues
    _top = top_issues(findings, catalog, 1)
    _cards = []
    if _top:
        _cid, _f = _top[0]
        _cards.append(("risk", "Biggest risk", e(catalog[_cid]["checkpoint"]), e(_f.get("evidence") or "")))
    if _scored:
        _lk, _lv = min(_scored, key=lambda kv: kv[1]["score"])
        _cards.append(("opp", "Biggest opportunity", f"{e(SECTION_NAMES[_lk])} · {_lv['score']}",
                       f"{_lv['failing']} of {_lv.get('applies', _lv['total'])} checks to fix."
                       if _lv.get("failing") else e(_lv.get("rating") or "")))
    if _d is not None:
        _hi = max(int(_prev["score"]), int(_sc), 1)
        _bars = "".join(f"<i style='height:{max(8, 100 * v / _hi):.0f}%'{' class=on' if j else ''}></i>"
                        for j, v in enumerate((int(_prev["score"]), int(_sc))))
        _cards.append(("trend", "Score trend", f"{_prev['score']} → {_sc}", f"<div class='spark'>{_bars}</div>"))
    elif st["Need Access"]:
        _cards.append(("key", "Needs access", f"{st['Need Access']} checks",
                       "Search Console and Analytics access unlock these."))
    if _cards:
        P.append("<div class='hcards'>" + "".join(
            f"<div class='hc'><div class='hc-h'>{_svg(_IC[k], 'hi')}<span class='hlbl'>{t}</span></div>"
            f"<b>{v}</b>" + (d if d.startswith("<div") else f"<p>{d}</p>") + "</div>"
            for k, t, v, d in _cards) + "</div>")

    # THE PLAN: the roadmap's phases, 01 / 02 / 03.
    if summary and summary.get("roadmap"):
        P.append("<section class='rcard'><div class='hlbl'>The plan</div><div class='hplan'>")
        for n, ph in enumerate(summary["roadmap"], 1):
            m = re.match(r"^Phase\s*\d+\s*[-\u2013\u2014]\s*(.*?)\s*\((.*)\)\s*$", str(ph.get("phase") or ""))
            name, when = (m.group(1), m.group(2)) if m else (ph.get("phase") or "", "")
            acts = list(ph.get("actions") or [])
            li = lambda xs: "".join(f"<li>{e(x)}</li>" for x in xs)
            P.append(f"<div class='hst'><div class='hst-n'>{n:02d}</div><h4>{e(name)}</h4>"
                     f"<small>{e(when)}{' · ' if when else ''}{len(acts)} item{'' if len(acts) == 1 else 's'}</small>"
                     f"<ul>{li(acts[:3])}</ul>"
                     + (f"<details><summary>+{len(acts) - 3} more</summary><ul>{li(acts[3:])}</ul></details>"
                        if len(acts) > 3 else "") + "</div>")
        P.append("</div></section>")

    # EVERY AREA (kiri 1/2): radar of the scored areas. A click moves the radar
    # aside, a list of areas under it, and that area's checks in a panel.
    _SEVD = {"Critical": "#8A2E7E", "High": "#B0567F", "Medium": "#F1B434"}
    _rad = sorted(_scored, key=lambda kv: kv[1]["score"])
    _all = _rad + [(k, v) for k, v in ((k, sc["sections"].get(k)) for k in ORDER)
                   if v and v.get("score") is None and any(
                       catalog.get(c, {}).get("prefix") == k for c in findings)]
    _N = len(_rad)

    def _pt(i, v):
        a = -_m.pi / 2 + 2 * _m.pi * i / max(_N, 1)
        return 200 + 130 * v / 100 * _m.cos(a), 200 + 130 * v / 100 * _m.sin(a)
    if _all:
        _svgr = ""
        if _N >= 3:
            _poly = lambda vals: " ".join("%.1f,%.1f" % _pt(i, v) for i, v in enumerate(vals))
            _svgr = ("<svg class='rd' viewBox='0 0 400 400'><defs><linearGradient id='rdg' x1='0' y1='0' x2='1' y2='1'>"
                     "<stop offset='0' stop-color='#0066B3' stop-opacity='.22'/><stop offset='1' stop-color='#8A2E7E' stop-opacity='.18'/>"
                     "</linearGradient></defs>"
                     + "".join(f"<polygon points='{_poly([g] * _N)}' class='rd-g'/>" for g in (25, 50, 75, 100))
                     + "".join(f"<line x1='200' y1='200' x2='{_pt(i, 100)[0]:.1f}' y2='{_pt(i, 100)[1]:.1f}' class='rd-s'/>"
                               for i in range(_N))
                     + f"<polygon points='{_poly([v['score'] for _k, v in _rad])}' class='rd-p'/>")
            for i, (k, v) in enumerate(_rad):
                x, y = _pt(i, v["score"])
                lx, ly = _pt(i, 118)
                anc = "middle" if abs(lx - 200) < 20 else ("start" if lx > 200 else "end")
                _svgr += (f"<g class='rl' data-a='{k}' tabindex='0'><title>{e(SECTION_NAMES[k])} {v['score']}</title>"
                          f"<circle cx='{x:.1f}' cy='{y:.1f}' r='5' fill='{_mk(v['score'])}'/>"
                          f"<text x='{lx:.0f}' y='{ly:.0f}' text-anchor='{anc}' dominant-baseline='middle'>"
                          f"{e(SECTION_NAMES[k])} <tspan style='fill:{_mk(v['score'])}'>{v['score']}</tspan></text></g>")
            _svgr += "</svg>"
        _rows = "".join(
            f"<button type='button' class='rli' data-a='{k}'><i style='background:{_mk(v['score'])}'></i>"
            f"<span>{e(SECTION_NAMES[k])}</span><b>{v['score'] if v['score'] is not None else '-'}</b></button>"
            for k, v in _all)
        P.append("<section class='rcard ax" + ("" if _svgr else " open") + "'><div class='ax-top'><span class='hlbl'>Every area</span>"
                 "<button type='button' class='ax-x'>Close</button></div>"
                 f"<div class='ax-l'>{_svgr}<div class='rls'><div>{_rows}</div></div></div><div class='ax-p'><div class='ax-pi'>")
        _SO = {s_: i for i, s_ in enumerate(SEV_ORDER)}
        for k, v in _all:
            rows = [(cid, f) for cid, f in findings.items() if catalog.get(cid, {}).get("prefix") == k]
            fix = sorted([r for r in rows if r[1]["status"] in ("Fail", "Not Implemented")],
                         key=lambda r: (_SO.get(r[1]["severity"], 9), r[0]))
            warn = [r for r in rows if r[1]["status"] == "Warning"]
            ok = [r for r in rows if r[1]["status"] in ("Pass", "Info")]
            na = [r for r in rows if r[1]["status"] == "Need Access"]
            s_ = v["score"]

            def _item(cid, f):
                _qw = "<span class='qwin'>⚡ Quick win</span>" if k in QUICK else ""
                return (f"<div class='fx'><i style='background:{_SEVD.get(f['severity'], '#A9B6C8')}'></i><div>"
                        f"<b>{e(catalog[cid]['checkpoint'])}{_lamp(cid, f['status'])}{_qw}</b>"
                        + (f"<p>{e(f['evidence'])}</p>" if f.get("evidence") else "")
                        + _value_block(f.get("value"))
                        + (f"<div class='fx-do'>{e(f['recommendation'])}</div>" if f.get("recommendation") else "")
                        + f"</div><em>{e(f['severity'])}</em></div>")
            _pill = lambda rs: "<div class='oks'>" + "".join(
                f"<span>{e(catalog[c]['checkpoint'])}</span>" for c, _f in rs) + "</div>"
            P.append(f"<div class='apn' id='a-{k}' data-a='{k}'><div class='apn-h'>{e(SECTION_NAMES[k])} "
                     f"<b style='color:{'#8A2E7E' if s_ is not None and s_ < 40 else 'inherit'}'>{s_ if s_ is not None else ''}</b></div>"
                     f"<div class='apn-m'><span><b>{len(fix)}</b>to fix</span><span><b>{len(ok)}</b>passing</span>"
                     f"<span><b>{len(na)}</b>need access</span></div>"
                     + (f"<h4>To fix</h4>{''.join(_item(c, f) for c, f in fix)}" if fix else "")
                     + (f"<h4>Worth a look</h4>{''.join(_item(c, f) for c, f in warn)}" if warn else "")
                     + (f"<h4>Passing</h4>{_pill(ok)}" if ok else "")
                     + (f"<h4>Need access</h4>{_pill(na)}" if na else "")
                     + "</div>")
        P.append("</div></div></section>")

    # KEYWORD RANKINGS
    rk = ((meta.get("extras") or {}).get("rankings") or {})
    if rk.get("available") and rk.get("rows"):
        P.append("<h2>Keyword rankings &amp; industry benchmarks</h2>")
        P.append(f"<div class='note'>Keywords this domain already ranks for in "
                 f"{e(rk.get('location'))}, ordered by position. "
                 f"<b>{rk.get('top10', 0)} of {rk.get('total', 0)}</b> sit on page "
                 f"one. Volume and difficulty are third-party estimates, not "
                 f"measurements of this site.</div>")
        P.append("<table><tr><th>Keyword</th><th style='width:64px'>Pos.</th>"
                 "<th style='width:86px'>Volume</th><th style='width:92px'>Difficulty"
                 "</th><th>Ranking URL</th></tr>")
        for r in rk["rows"][:25]:
            pos = r.get("position")
            vol = r.get("search_volume")
            dif = r.get("difficulty")
            pos_cell = (f"<b>{pos}</b>" if isinstance(pos, int) and pos <= 10
                        else e(pos if pos is not None else "—"))
            P.append(f"<tr><td>{e(r.get('keyword'))}</td>"
                     f"<td class='num'>{pos_cell}</td>"
                     f"<td class='num'>{format(vol, ',') if isinstance(vol, int) else '—'}</td>"
                     f"<td class='num'>{e(dif) if dif is not None else '—'}</td>"
                     f"<td><div class='ev'>"
                     f"{e((r.get('url') or '').split('//')[-1])}</div></td></tr>")
        P.append("</table>")
    elif rk and not rk.get("available"):
        P.append("<h2>Keyword rankings &amp; industry benchmarks</h2>"
                 f"<div class='note'>Not collected — {e(rk.get('reason'))}. "
                 f"This section is omitted rather than estimated.</div>")

    # The legend for the lightbulb, placed after the full record rather than in
    # the header — it only means anything once the reader has seen one.
    if any(is_judged(cid) and f.get("status") not in ("Need Access", "N/A")
           for cid, f in findings.items()):
        P.append(f"<div class='rlegend'>{LAMP} {JUDGED_NOTE}</div>")

    if meta.get("build"):
        P.append(f"<div style='margin-top:40px;padding-top:18px;"
                 f"border-top:1px solid var(--line);color:var(--muted);font-size:12px'>"
                 f"Generated by Vici Audit Engine · {e(meta['build'])}</div>")
    # kiri 1/2: the score counts up; the area radar opens a panel. Every change
    # is a transition, never a jump: panel content cross-fades, its height eases.
    P.append("""<script>(function(){
var r=document.querySelector('.oring'),n=document.querySelector('.onum');
if(r&&n&&n.dataset.n){var c=+r.dataset.c,to=+r.getAttribute('stroke-dashoffset'),t=+n.dataset.n,s=null;
r.setAttribute('stroke-dashoffset',c);n.textContent='0';
function f(ts){if(!s)s=ts;var p=Math.min(1,(ts-s)/1200),k=1-Math.pow(1-p,3);
r.setAttribute('stroke-dashoffset',c+(to-c)*k);n.textContent=Math.round(t*k);if(p<1)requestAnimationFrame(f);}
requestAnimationFrame(f);}
var ax=document.querySelector('.ax');if(!ax)return;
var pp=ax.querySelector('.ax-p'),pi=ax.querySelector('.ax-pi'),cur=null,busy=0;
function mark(k){ax.querySelectorAll('.rl,.rli,.apn').forEach(function(el){el.classList.toggle('on',el.dataset.a===k)})}
function show(k){if(k===cur&&ax.classList.contains('open'))return;
if(!ax.classList.contains('open')||!cur){cur=k;mark(k);pp.scrollTop=0;ax.classList.add('open');
var b=ax.getBoundingClientRect();if(b.top<0||b.top>innerHeight*.5)ax.scrollIntoView({behavior:'smooth',block:'start'});return;}
cur=k;var id=++busy;ax.querySelectorAll('.rl,.rli').forEach(function(el){el.classList.toggle('on',el.dataset.a===k)});
pp.style.height=pp.offsetHeight+'px';pi.classList.add('fade');
setTimeout(function(){if(id!==busy)return;ax.querySelectorAll('.apn').forEach(function(el){el.classList.toggle('on',el.dataset.a===k)});
pp.scrollTop=0;pp.style.height=Math.min(pi.scrollHeight,parseFloat(getComputedStyle(pp).maxHeight)||1e4)+'px';pi.classList.remove('fade');
setTimeout(function(){if(id===busy)pp.style.height=''},380);},180);}
ax.querySelectorAll('.rl,.rli').forEach(function(el){el.addEventListener('click',function(){show(el.dataset.a)});
el.addEventListener('keydown',function(ev){if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();show(el.dataset.a)}});});
ax.querySelectorAll('.rli').forEach(function(b){var d=ax.querySelector('.rl[data-a="'+b.dataset.a+'"]');
b.addEventListener('mouseenter',function(){d&&d.classList.add('hv')});b.addEventListener('mouseleave',function(){d&&d.classList.remove('hv')});});
ax.querySelector('.ax-x').addEventListener('click',function(){ax.classList.remove('open');cur=null;
setTimeout(function(){if(!cur)mark(null)},450)});
var h=location.hash.match(/^#a-([A-Z0-9]+)$/);if(h&&ax.querySelector('.apn[data-a="'+h[1]+'"]'))show(h[1]);
else if(!ax.querySelector('.rd')){var f0=ax.querySelector('.rli');f0&&show(f0.dataset.a);}
})();</script>""")
    P.append("</div></body></html>")
    return "\n".join(P)

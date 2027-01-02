"""
Operator UI — dashboard and live job status.

Server-rendered HTML, no build step. For an internal tool that is the right
trade: zero frontend toolchain, and the dev team can change it without a
bundler. The finished report itself is rendered by engine/report.py.
"""
from __future__ import annotations
import html as _h
import json as _json
import os
import time as _time

from .config import cfg
from . import version
from engine.report import extension_link as _ext_link

# How long a run may go without a progress update before the page stops
# pretending it is still working. Generous on purpose: the judgment layer can sit
# quiet for a while between steps, and calling a live run dead is a worse error
# than taking a few extra minutes to notice a dead one.
STALE_AFTER_S = int(os.getenv("STALE_AFTER_S", "600"))

CSS = """
/*
 * adtini design system.
 *
 * This tool is going to live inside adtini, so it should not arrive looking
 * like a different product bolted on. Everything here is read off the
 * workflow and forecast screens: the navy rail, the navy table header with
 * white type, soft pastel status pills with dark text, fully-rounded action
 * buttons in gold / orange / navy, and a pale blue-grey page behind white
 * cards.
 *
 * Two deliberate departures. Severity keeps its ordinal blue ramp, because a
 * ranked scale must not be recolored into adtini's categorical pastels — the
 * ordering is the information. And the score ring keeps one hue, for the same
 * reason it always has: length carries magnitude.
 */
:root{
 /* SAMPLED OFF AN ADTINI SCREENSHOT, NOT MATCHED BY EYE.
    Every value below is the modal pixel of the region it names. Eyeballing
    got --rail to #12356b and --gold to #f0b429, both close enough to look
    right in isolation and both visibly wrong the moment the two apps sit
    side by side in adjacent tabs, which is the only way anyone sees them. */
 --navy:#0c284c; --navy-2:#081d38; --navy-line:#1d4a8a;
 --rail-bg:#1c5ba6;                      /* the left menu, exactly */
 --blue:#1668c1; --blue-dk:#12539c;
 --gold:#e8ac3e; --gold-dk:#cf9421;
 --orange:#e2691a;
 --plane:#f1f2f4; --surface:#ffffff; --line:#dfe4ec; --line-2:#eceff4;
 --ink:#1b2733; --ink2:#48566b; --muted:#7d8a9c; --track:#e8ecf2;
 --seq:#1668c1;
 --good:#1a7f4b; --warning:#b7791f; --serious:#c05621; --critical:#c53030;
 --pill-green:#d4ecd9; --pill-green-ink:#1a6b3c;
 --pill-blue:#d3e5f7; --pill-blue-ink:#12539c;
 --pill-pink:#fad4d4; --pill-pink-ink:#9b2c2c;
 --pill-purple:#e8d5f2; --pill-purple-ink:#6b2f8f;
 --pill-grey:#e6eaf0; --pill-grey-ink:#48566b;
 --rail:64px;
}
*{box-sizing:border-box}
/* NOT ROBOTO. Measured, not guessed.
   "Roboto, the same face adtini uses" was an assumption written down as a
   comment and then trusted for six builds. Setting adtini's own heading next
   to candidates at matched cap height settles it: the ink box of "Workflow"
   has an aspect ratio of 6.11 in adtini, 6.09 in Arial, and 5.44 in Roboto.
   Roboto is visibly narrower — that IS the mismatch, and it is why loading a
   webfont made it worse rather than better.
   So: no webfont at all. The system stack resolves to the same face adtini
   gets on the same machine, which is match by construction rather than by
   my picking a lookalike off Google Fonts. If adtini turns out to name a
   licensed face, this one line is where it goes. */
body{margin:0;background:var(--plane);color:var(--ink);
 font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,
 "Helvetica Neue",sans-serif;
 -webkit-font-smoothing:antialiased}

/* ---- chrome: rail, top bar, breadcrumb ---- */
.rail{position:fixed;left:0;top:0;bottom:0;width:var(--rail);background:var(--rail-bg);
 display:flex;flex-direction:column;align-items:center;padding:16px 0;gap:8px;z-index:20}
.rail a,.rail span{width:40px;height:40px;border-radius:12px;display:flex;
 align-items:center;justify-content:center;color:#93aed2;font-size:19px;
 text-decoration:none}
.rail a:hover{background:rgba(255,255,255,.08);text-decoration:none}
.rail .on{background:var(--gold);color:var(--navy)}
.rail .sp{flex:1}
.topbar{position:sticky;top:0;z-index:15;background:var(--surface);
 border-bottom:1px solid var(--line);height:60px;display:flex;align-items:center;
 gap:18px;padding:0 30px;margin-left:var(--rail)}
.topbar .burger{color:var(--ink2);font-size:20px;line-height:1}
.topbar h1{font-size:22px;font-weight:500;margin:0;letter-spacing:-.01em;
 white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.topbar .right{margin-left:auto;display:flex;align-items:center;gap:16px;
 font-size:14px;color:var(--ink2)}
.crumb{margin-left:var(--rail);padding:14px 30px 0;font-size:12.5px;color:var(--muted)}
.crumb a{color:var(--muted);text-decoration:underline}
.crumb a:hover{color:var(--blue)}
/* Full width, the way adtini runs. A 1180px column inside a 2500px window
   rendered this at half scale next to the app it is meant to sit inside. */
.wrap{margin-left:var(--rail);padding:18px 30px 70px}

h2{font-size:13px;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);
 margin:26px 0 10px;font-weight:700}
h3{font-size:16px;margin:0 0 8px;font-weight:600}
.sub{color:var(--ink2);font-size:13.5px}
.sm{font-size:13px}
a{color:var(--blue);text-decoration:none}
a:hover{text-decoration:underline}
code{font:12.5px ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--ink2)}

/* ---- cards ---- */
.card{background:var(--surface);border:1px solid var(--line);border-radius:10px;
 padding:22px 26px;
 transition:box-shadow .15s ease, border-color .15s ease}
.card:hover{border-color:#cfdaea;box-shadow:0 4px 16px -10px rgba(18,53,107,.3)}

/* THE TOP BAR IS WHITE, because adtini's is white.
   It was a navy gradient for one build — asked for, and it did look good on
   its own. It also made this the one page in the suite whose header did not
   match the others, which is the opposite of the point: the rail and the bar
   are the two things a person recognizes before they read a word.
   The gradient did not go away, it moved. It is a 2px seam under the bar and
   the rule under every heading, where it reads as finish rather than as a
   different product. */
.topbar{background:var(--surface);border-bottom:1px solid var(--line);
 box-shadow:0 2px 0 -1px rgba(0,0,0,.03)}
.topbar:after{content:'';position:absolute;left:0;right:0;bottom:-2px;height:2px;
 background:linear-gradient(90deg,var(--rail-bg) 0%,var(--blue) 38%,
 rgba(28,91,166,0) 88%)}
.topbar h1{color:#1e1e1e;font-weight:700;letter-spacing:-.015em}
.topbar .burger{color:#5c6673}
.topbar .right{color:var(--ink2)}
.bstamp{font:11.5px ui-monospace,SFMono-Regular,Menlo,monospace;
 color:var(--muted);letter-spacing:.01em;white-space:nowrap;opacity:.75}
.bstamp:hover{opacity:1}

/* ---- hover help ----
   Every one of these lines was true and none of them was needed twice. On
   screen together they turned a nine-field form into a wall of grey prose,
   and the fields themselves stopped being findable. They are on an `i` now:
   there when someone wants them, gone when they don't. */
.tip{display:inline-flex;align-items:center;justify-content:center;
 width:14px;height:14px;border-radius:50%;border:1px solid var(--line);
 color:var(--muted);font-size:10px;font-weight:700;font-style:normal;
 margin-left:6px;cursor:help;position:relative;vertical-align:1px;
 background:var(--surface);letter-spacing:0;text-transform:none}
.tip:hover{border-color:var(--blue);color:var(--blue)}
/* THE BUBBLE LEFT THE MARKER. HERE IS WHY IT HAD TO.
   ---------------------------------------------------
   It was an ::after on .tip, absolutely positioned, 270px wide — and half
   the markers on the consent page sit inside `overflow-x:auto` table
   wrappers. Two things went wrong there, both invisible in isolation:

     1. FLICKER. The 270px bubble overflowed the scroll container, which
        grew a horizontal scrollbar, which reflowed the row, which moved the
        marker out from under the pointer, which hid the bubble, which
        removed the scrollbar, which moved the marker back. The cursor
        flipped between arrow and question mark several times a second. It
        was not a hover that failed to work; it was a hover working twice a
        frame.
     2. CLIPPING. `overflow-x:auto` makes overflow-y a scroll container too,
        so a bubble rendered ABOVE a table header was cut off at the top of
        the wrapper — the one place a header tooltip has to appear.

   No amount of z-index fixes either: an element cannot escape an ancestor
   that scrolls. So there is exactly one bubble, it lives on <body>, it is
   position:fixed, and JS moves it. It cannot reflow anything, cannot be
   clipped by anything, and cannot be hovered — which is what kills the loop. */
#tipbox{position:fixed;z-index:200;max-width:300px;padding:9px 12px;
 border-radius:12px;background:var(--navy);color:#fff;font-size:12.5px;
 font-weight:400;line-height:1.5;text-align:left;pointer-events:none;
 opacity:0;transition:opacity .1s;box-shadow:0 6px 20px rgba(11,29,51,.22);
 letter-spacing:0;text-transform:none;font-style:normal}
#tipbox.on{opacity:1}

.pfilter{width:100%;margin:0 0 5px;padding:6px 10px;font-size:13px;
 border:1px solid var(--line);border-radius:8px;background:#fff;
 color:var(--ink);display:none}
.pfilter:focus{outline:2px solid var(--blue);outline-offset:1px}

/* ---- report tabs ---- */
/* kiri 1/2: the Order Details tab bar from Pacing (adtini-pacing look.css .pagetabs) */
.ctabs{display:flex;background:#1C4C7E;border-radius:16px;overflow:hidden;margin:0 0 14px}
.ctab{flex:1 1 0;text-align:center;padding:11px 12px 9px;font-size:13px;font-weight:500;color:#fff;border-bottom:3px solid transparent}
.ctab:hover{text-decoration:none;color:#fff;background:rgba(255,255,255,.14)}
.ctab.on{border-bottom-color:#F1B434;font-weight:600}
/* kiri 1/2: other runs fold into a dropdown */
.otop .csibs{float:right;margin:2px 0 0 12px}
.csibs{position:relative;display:flex;justify-content:flex-end;margin:0 0 14px}
.csibs summary{list-style:none;cursor:pointer;display:inline-flex;align-items:center;gap:7px;font-size:13px;font-weight:500;
 color:var(--blue);background:#fff;border:1px solid var(--line);border-radius:999px;padding:6px 12px 6px 10px;transition:border-color .15s,box-shadow .15s}
.csibs summary::-webkit-details-marker{display:none}
.csibs summary:hover,.csibs[open] summary{border-color:var(--blue);box-shadow:0 2px 8px rgba(28,76,126,.12)}
.csibs summary svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.csibs summary b{display:grid;place-items:center;min-width:18px;height:18px;padding:0 5px;border-radius:9px;background:#E8EEF6;font-size:11.5px;font-weight:600}
.csibs summary .cv{width:12px;height:12px;transition:transform .2s}.csibs[open] .cv{transform:rotate(180deg)}
.csibs-m{position:absolute;right:0;top:calc(100% + 6px);z-index:30;min-width:240px;background:#fff;border:1px solid var(--line);
 border-radius:12px;box-shadow:0 10px 30px rgba(16,24,40,.16);padding:6px}
.csibs-m a{display:flex;justify-content:space-between;align-items:center;gap:14px;padding:8px 10px;border-radius:8px;font-size:13.5px;color:var(--navy)}
.csibs-m a:hover{text-decoration:none;background:#F3F6FA}
.csibs .k{font-size:12px;color:#5B6678;background:#EEF1F5;border-radius:999px;padding:2px 9px}

/* ---- audit form layout ---- */
.fgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));
 gap:12px;margin-top:12px}
.hint{color:var(--muted);margin-top:4px;line-height:1.45}
.jobs{display:flex;flex-wrap:wrap;gap:10px}
.job{display:flex;align-items:center;gap:9px;cursor:pointer;
 border:1px solid var(--line);border-radius:14px;padding:11px 16px;
 background:var(--surface);flex:1;min-width:270px;font-size:14px}
.job:hover{border-color:var(--blue)}
.job:has(input:checked){border-color:var(--blue);background:#eef5fd}
.job input{position:absolute;opacity:0;pointer-events:none}
.job b{font-weight:600;color:var(--ink)}
.job .note{color:var(--muted);font-weight:400;font-size:12.5px;flex-basis:100%;
 margin-left:29px;margin-top:-2px}
.job .tick{width:20px;height:20px;border-radius:50%;border:1.5px solid var(--line);
 display:inline-flex;align-items:center;justify-content:center;flex:none;
 color:transparent;background:var(--surface)}
.job:has(input:checked) .tick{background:var(--blue);border-color:var(--blue);
 color:#fff}
/* A settings block belongs to the job above it, so it is hidden when that job
   is off rather than sitting there inert — a control you cannot act on is
   noise, and this form had seven of them. */
.joblet{display:none;margin-top:14px;padding:14px 16px;border-radius:14px;
 background:var(--plane);border:1px solid var(--line-2)}
.joblet.on{display:block}
.ph-wrap{display:flex;flex-wrap:wrap;gap:8px}
/* Crawl settings, beside Max pages. Same control, deliberately lighter: a
   dashed edge and a smaller body so the row reads as "leave these alone"
   rather than as two more phases to decide about. */
.crawlrow{display:flex;flex-wrap:wrap;gap:22px;align-items:flex-start;
 margin-top:14px}
.ph--set{padding:6px 12px 6px 9px;border-radius:9px;font-size:12.5px;
 font-weight:400;border-style:dashed;gap:6px}
.ph--set .tick{width:13px;height:13px;border-radius:4px}
.ph--set .tick svg{width:8px;height:8px}
.ph--set .note{font-size:11.5px}
.ph--set:has(input:checked){border-style:solid}

/* ---- market pills ---- */
.geobox{display:flex;flex-wrap:wrap;gap:6px;align-items:center;
 border:1px solid var(--line);border-radius:10px;background:var(--surface);
 padding:6px 8px;min-height:41px}
.geobox:focus-within{border-color:var(--blue);
 box-shadow:0 0 0 3px rgba(28,91,166,.12)}
.geoin{flex:1;min-width:150px;border:0!important;outline:none;padding:3px 2px!important;
 font:inherit;font-size:14px;background:transparent;box-shadow:none!important}
.gp{display:inline-flex;align-items:center;gap:6px;font-size:12.5px;
 padding:3px 5px 3px 10px;border-radius:20px;white-space:nowrap;
 background:#e8eff8;color:var(--navy);border:1px solid #cfe0f4}
/* A market with no state gets amber, not red. It is not invalid input — it is
   input we cannot attribute to a body of law, which is a smaller and more
   accurate claim, and the person may well not care about that one. */
.gp.bad{background:#fdf3e2;color:#8a6212;border-color:var(--gold)}
.gp .st{font-weight:600;opacity:.75;font-size:11px}
.gp b{font-weight:500}
.gp button{background:none;border:0;cursor:pointer;color:inherit;opacity:.55;
 font-size:15px;line-height:1;padding:0 3px;border-radius:50%}
.gp button:hover{opacity:1;background:rgba(0,0,0,.07)}
label .note{color:var(--muted);font-weight:400;font-size:12px;
 margin-left:5px;letter-spacing:0;text-transform:none}
.tgrow{display:flex;flex-wrap:wrap;gap:5px;margin-top:2px}
.tg{padding:4px 11px!important;border-radius:20px;font-size:12.5px!important;
 font-weight:500!important;border:1px solid var(--line)!important;
 background:var(--surface)!important;color:var(--ink2)!important;
 cursor:pointer;line-height:1.4}
.tg:hover{border-color:var(--blue)!important;color:var(--blue)!important;
 filter:none!important}
.tg.on{background:var(--navy)!important;border-color:var(--navy)!important;
 color:#fff!important}
/* A state the markets imply but nobody has confirmed reads as a suggestion,
   not a selection — outlined rather than filled, so "we worked this out" and
   "you chose this" never look identical. */
.tg.auto{background:#e8eff8!important;border-color:var(--blue)!important;
 color:var(--navy)!important}
.spill{display:inline-flex;align-items:center;gap:5px;font-size:12px;
 font-weight:600;padding:2px 9px;border-radius:20px;margin:0 5px 5px 0;
 background:var(--pill-green);color:var(--pill-green-ink)}
.spill.none{background:var(--surface-2,#eef1f5);color:var(--muted);
 font-weight:500}

/* ---- forms ---- */
/* The form lays ITSELF out now, in `.fgrid` rows sized to their content.
   This forced every direct child into a fixed five-column grid — fine for the
   four fields it was written for, and it turned an eleven-field form into a
   collage the moment the fields were reordered. */
form#auditform{display:block}
label{display:block;font-size:12px;color:var(--ink2);margin-bottom:4px;font-weight:600}
input,select{width:100%;padding:10px 13px;border:1px solid var(--line);border-radius:10px;
 background:var(--surface);color:var(--ink);font:inherit;font-size:14.5px}
input:focus,select:focus{outline:none;border-color:var(--blue);
 box-shadow:0 0 0 2px rgba(22,104,193,.14)}
button{padding:10px 24px;border:0;border-radius:20px;background:var(--blue);color:#fff;
 font:inherit;font-weight:500;font-size:14px;cursor:pointer;white-space:nowrap}
button:hover{filter:brightness(1.07)}
/* The secondary action on the form. Same shape as the primary so it reads as a
   sibling rather than a downgrade — they do different jobs, not the same job
   at different strengths. */
button.alt{background:var(--surface);color:var(--navy);
 border:1px solid var(--line);font-weight:600}
button.alt:hover{border-color:var(--navy);color:var(--navy);filter:none;
 background:#f2f6fb}

/* Action buttons, adtini's rounded pill family. */
.btn{display:inline-block;padding:8px 20px;border-radius:20px;background:var(--blue);
 color:#fff;font-size:13.5px;font-weight:500;border:1px solid transparent}
.btn:hover{text-decoration:none;filter:brightness(1.07)}
.btn.ghost{background:var(--surface);color:var(--blue);border-color:var(--line)}
.btn.ghost:hover{border-color:var(--blue);filter:none}
.btn.navy{background:var(--navy);color:#fff}
.btn.gold{background:var(--gold);color:var(--navy-2)}
.btn.orange{background:var(--orange);color:#fff}
.del{background:var(--surface);color:var(--muted);border:1px solid var(--line);
 padding:7px 18px;border-radius:20px;font-size:13.5px;font-weight:500}
.del:hover{color:#fff;background:var(--critical);border-color:var(--critical);filter:none}
.del.wide{margin-top:8px;width:100%}

/* ---- tables: navy header, white body ---- */
table{width:100%;border-collapse:collapse;font-size:14px;margin-top:8px;
 background:var(--surface)}
th{text-align:left;font-weight:500;color:#fff;background:var(--navy);font-size:14px;
 padding:15px 16px;white-space:nowrap}
th:first-child{border-radius:10px 0 0 0} th:last-child{border-radius:0 4px 0 0}
td{padding:15px 16px;border-bottom:1px solid var(--line-2)}
tr:hover td{background:#f8fafc}
td.num{text-align:right;font-variant-numeric:tabular-nums}
table.sub{margin-top:8px;font-size:12px;border:1px solid var(--line);border-radius:10px}
table.sub td{padding:7px 9px}
td.hw{color:var(--muted);white-space:nowrap;font-variant-numeric:tabular-nums}

/* ---- phase toggles: pills you press, not boxes you tick ----
   Five checkboxes in a grid read as a settings dialog. The same five as
   pressable pills read as a choice you are making about this run, which is
   what they are — and the state is legible from across the room. */
.phases{display:flex;flex-wrap:wrap;gap:8px}
.ph{position:relative;display:inline-flex;align-items:center;gap:8px;
 padding:9px 16px 9px 13px;border-radius:22px;border:1px solid var(--line);
 background:var(--surface);font-size:13.5px;font-weight:500;color:var(--ink2);
 cursor:pointer;margin:0;transition:.14s ease;user-select:none;line-height:1.2}
.ph:hover{border-color:var(--blue);color:var(--blue)}
.ph input{position:absolute;opacity:0;width:0;height:0;margin:0}
.ph .tick{width:16px;height:16px;border-radius:50%;border:1.5px solid var(--line);
 display:inline-flex;align-items:center;justify-content:center;flex:none;
 transition:.14s ease}
.ph .tick svg{width:9px;height:9px;opacity:0;transition:.14s ease;
 stroke:#fff;stroke-width:3.4;fill:none;stroke-linecap:round;stroke-linejoin:round}
.ph .note{color:var(--muted);font-weight:400;font-size:12.5px}
.ph input:checked ~ .tick{background:var(--blue);border-color:var(--blue)}
.ph input:checked ~ .tick svg{opacity:1}
.ph:has(input:checked){border-color:var(--blue);background:#eef5fd;color:var(--blue-dk)}
.ph:has(input:checked) .note{color:#4a7fbe}
.ph:has(input:focus-visible){box-shadow:0 0 0 3px rgba(22,104,193,.18)}
.ph:has(input:disabled){opacity:.55;cursor:not-allowed;background:var(--line-2)}
.ph:has(input:disabled):hover{border-color:var(--line);color:var(--ink2)}

/* ---- pills ---- */
.chip{display:inline-flex;align-items:center;gap:6px;font-size:12.5px;font-weight:500;
 padding:5px 15px;border-radius:20px;background:var(--pill-grey);
 color:var(--pill-grey-ink);border:0;white-space:nowrap}
.chip b{width:6px;height:6px;border-radius:50%;display:inline-block}
.chip.ready{background:var(--pill-green);color:var(--pill-green-ink)}
.chip.run{background:var(--pill-blue);color:var(--pill-blue-ink)}
.chip.stop{background:var(--pill-pink);color:var(--pill-pink-ink)}
.chip.hold{background:var(--pill-purple);color:var(--pill-purple-ink)}
.chip.build{background:var(--navy);color:#fff}

/* `.vrow` / `.vpill` / `.vdet` were the access pills' own block. The status
   moved onto the field it describes, so the rules went with it — leaving dead
   CSS behind is how the next person restores the duplication by accident. */

/* ---- access badge, worn by the picker it describes ----
   The three access pills used to sit in their own block above the three
   dropdowns, naming the same property twice on the same screen. The status
   belongs to the field, so it is worn by the field: the mark and one word on
   the label, the explanation under the select when there is anything to
   explain, and nothing at all when the answer is simply yes. */
.amark{display:inline-flex;align-items:center;gap:5px;font-size:11px;
 font-weight:600;letter-spacing:.02em;padding:2px 9px;border-radius:20px;
 white-space:nowrap;vertical-align:middle;margin-left:7px;text-transform:none}
.amark b{font-size:10px;line-height:1}
/* NAMESPACED ON PURPOSE. The first cut used `.amark.good/.warn/.bad`, and
   `.warn` is already a callout box elsewhere in this stylesheet — 8px of
   padding and a 3px gold border — so the amber badge silently rendered 14px
   taller than the green one and knocked its whole column out of alignment
   with the other two. A shared generic class name is a collision waiting for
   the next person; these three cannot be reused by accident. */
.amark--ok{background:var(--pill-green);color:var(--pill-green-ink)}
.amark--hold{background:#fbecc8;color:#8a5d05}
.amark--no{background:var(--pill-pink);color:var(--pill-pink-ink)}
.anote{font-size:12.5px;color:var(--ink2);margin-top:5px;line-height:1.5}

/* ---- stat strip ---- */
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;
 margin-top:14px}
/* A tile that reacts. The numbers were correct and completely inert — this is
   a screen someone looks at twenty times a day, and a surface that answers the
   cursor is the cheapest way to make a tool feel alive rather than printed. */
.stat{background:var(--surface);border:1px solid var(--line);border-radius:10px;
 padding:16px 18px;position:relative;overflow:hidden;
 transition:transform .15s ease, box-shadow .15s ease, border-color .15s ease}
.stat::before{content:'';position:absolute;left:0;top:0;bottom:0;width:3px;
 background:var(--edge,var(--seq));opacity:.9}
.stat:hover{transform:translateY(-2px);border-color:#c9d6e8;
 box-shadow:0 6px 18px -8px rgba(18,53,107,.28)}
.stat:has(.n:empty){opacity:.6}
.stat .n{font-size:28px;font-weight:700;letter-spacing:-.025em;
 font-variant-numeric:tabular-nums;line-height:1.15}
.stat .k{font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;
 color:var(--muted);margin-top:2px;font-weight:600}
.stat .k b{width:6px;height:6px;border-radius:50%;display:inline-block;
 margin-right:4px;vertical-align:1px}

/* ---- score ring: one hue, length carries magnitude ---- */
.ring{display:block}
.ring text{font:500 15px -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;fill:var(--ink);
 font-variant-numeric:tabular-nums}
.ring text.sm{font-size:11px;fill:var(--muted);font-weight:500}

/* ---- client rows ---- */
.crow{display:flex;gap:18px;align-items:flex-start;background:var(--surface);
 border:1px solid var(--line);border-radius:12px;padding:18px 22px;margin-bottom:10px}
.crow:hover{border-color:#c7d2e0}
.cscore{flex:none;padding-top:2px}
.cmain{flex:1;min-width:0}
.cname{font-size:16px;font-weight:500;color:var(--blue)}
.curl{margin-top:1px}
.cmeta{display:flex;gap:16px;flex-wrap:wrap;align-items:center;margin-top:7px;
 font-size:13.5px;color:var(--ink2)}
.cact{flex:none;display:flex;gap:6px;align-items:center}
.warn{margin-top:8px;font-size:12px;color:var(--ink2);background:#fdf6ec;
 border-left:3px solid var(--gold);border-radius:10px;padding:8px 11px}
.empty{color:var(--muted);padding:24px 0;text-align:center;font-size:13px}

/* ---- disclosure: adtini uses a tab strip; a details row is the same idea ---- */
.hist{margin-top:9px}
.hist summary{cursor:pointer;font-size:13.5px;color:var(--blue);
 list-style:none;display:inline-block;font-weight:600}
.hist summary::-webkit-details-marker{display:none}
.hist summary:before{content:"▸";margin-right:5px}
.hist[open] summary:before{content:"▾";margin-right:5px}

/* ---- progress ---- */
/* ONE BAR, AND IT MEANS SOMETHING.
   There were two moving at once — the phase rail sweeping and a second
   sweeping bar under the status line — which is a lot of motion to say
   nothing. A sweeping bar answers "is it alive"; the question people
   actually have is "how far through", and the pipeline knows enough to
   answer it. So the rail is determinate and the second bar is gone. */
.spin{display:inline-block;width:11px;height:11px;border:2px solid var(--track);
 border-top-color:var(--blue);border-radius:50%;animation:s .8s linear infinite;
 vertical-align:-1px}
@keyframes s{to{transform:rotate(360deg)}}
.bar{height:7px;background:var(--track);border-radius:10px;overflow:hidden;min-width:90px}
.bar>i{display:block;height:100%;background:var(--blue);border-radius:0 4px 4px 0}
.rail-p{position:relative;height:5px;background:var(--track);border-radius:3px;
 margin:18px 0 4px;overflow:hidden}
.rail-p>i{display:block;height:100%;background:var(--blue);border-radius:3px;
 transition:width .4s ease}
.rail-p.indet>i{width:38%;animation:slide 1.5s ease-in-out infinite}
@keyframes slide{0%{margin-left:-38%}100%{margin-left:100%}}
.steps{display:flex;gap:0;margin:20px 0 8px}
.steps div{flex:1;padding:8px 11px;font-size:12px;border-top:3px solid var(--track);
 color:var(--muted)}
.steps div.on{border-top-color:var(--gold);color:var(--ink);font-weight:600}
.steps div.done{border-top-color:var(--blue);color:var(--ink2)}
.marks{display:flex;justify-content:space-between;font-size:10.5px;color:var(--muted);
 letter-spacing:.03em}
.marks span.on{color:var(--ink);font-weight:700}
.marks span.done{color:var(--ink2)}
"""

from .brand import HEAD_TAGS as HEAD

STATUS_COLOR = {"ready": "var(--good)", "failed": "var(--critical)",
                "queued": "var(--muted)", "crawling": "var(--warning)",
                "checking": "var(--warning)", "scoring": "var(--warning)",
                "needs_capture": "var(--serious)",
                # Stopped on purpose. Grey, never red: it is not a failure and
                # it should not read like one in a list of runs.
                "canceled": "var(--muted)"}

# adtini states are pastel pills with dark text, not a dot beside grey text.
STATUS_PILL = {"ready": "ready", "failed": "stop", "queued": "",
               "crawling": "run", "checking": "run", "scoring": "run",
               "needs_capture": "hold", "canceled": ""}


def e(x):
    return _h.escape(str(x if x is not None else ""))


def _ring(score, size=44, stroke=5):
    """
    Score as a donut. Same encoding decision as the PDF gauge: length carries
    magnitude, one hue only. A None score draws an empty dashed ring and a dash
    — never a full ring at zero, which would read as "scored zero".
    """
    import math
    r = (size - stroke) / 2
    circ = 2 * math.pi * r
    c = size / 2
    if score is None:
        return (f"<svg class='ring' width='{size}' height='{size}' "
                f"viewBox='0 0 {size} {size}' role='img' aria-label='not scored'>"
                f"<circle cx='{c}' cy='{c}' r='{r}' fill='none' stroke='var(--line)' "
                f"stroke-width='{stroke}' stroke-dasharray='3 3'/>"
                f"<text class='sm' x='{c}' y='{c}' text-anchor='middle' "
                f"dominant-baseline='central'>—</text></svg>")
    off = circ * (1 - max(0.0, min(1.0, score / 100.0)))
    return (f"<svg class='ring' width='{size}' height='{size}' "
            f"viewBox='0 0 {size} {size}' role='img' aria-label='score {score} of 100'>"
            f"<circle cx='{c}' cy='{c}' r='{r}' fill='none' stroke='var(--track)' "
            f"stroke-width='{stroke}'/>"
            f"<circle cx='{c}' cy='{c}' r='{r}' fill='none' stroke='var(--seq)' "
            f"stroke-width='{stroke}' stroke-linecap='round' "
            f"stroke-dasharray='{circ:.2f}' stroke-dashoffset='{off:.2f}' "
            f"transform='rotate(-90 {c} {c})'/>"
            f"<text x='{c}' y='{c}' text-anchor='middle' "
            f"dominant-baseline='central'>{score}</text></svg>")


def _stat(n, label, dot=None, tip=""):
    """
    A tile whose accent bar carries the same color as its status dot.

    Seven tiles with an identical blue edge is decoration; seven where the edge
    means what the dot means is a row you can scan without reading. The dot
    stays too — color alone must never be the only carrier.
    """
    d = f"<b style='background:{dot}'></b>" if dot else ""
    edge = f" style='--edge:{dot}'" if dot else ""
    tp = f" data-tip='{e(tip)}'" if tip else ""
    return (f"<div class='stat'{edge}{tp}><div class='n'>{e(n)}</div>"
            f"<div class='k'>{d}{e(label)}</div></div>")


def _icon(path: str, size: int = 21) -> str:
    return (f"<svg width='{size}' height='{size}' viewBox='0 0 24 24' "
            f"fill='none' stroke='currentColor' stroke-width='1.9' "
            f"stroke-linecap='round' stroke-linejoin='round' "
            f"aria-hidden='true'>{path}</svg>")


# Inline SVG rather than Unicode glyphs. The glyph version rendered at wildly
# different sizes depending on which font happened to carry each codepoint —
# one icon came out full-size and the next as a 6px speck. A path is a path.
RAIL = (
    "<nav class='rail' aria-label='sections'>"
    # SITE SCANNER.
    #
    # ONE OBJECT, because every icon in adtini's rail is one object — a house,
    # a person, a briefcase, a chart. The first attempt drew a browser window
    # with a lens over it, which is the better picture of what this tool does
    # and completely illegible at 21px: three concentric strokes inside a 40px
    # gold tile came out as a smudged box. The extension icon can afford the
    # window because it also renders at 48 and 128. This one cannot, so it is
    # the lens alone — the half that carries the meaning.
    "<a href='/' class='on' title='Site Scanner'>"
    + _icon("<circle cx='10.5' cy='10.5' r='6.5'/>"
            "<path d='M15.2 15.2 20.5 20.5'/>", 20) +
    "</a>"
    "<a href='/visibility' title='AI visibility'>"
    + _icon("<circle cx='12' cy='12' r='9'/><path d='M12 3a9 9 0 0 1 0 18z'/>") +
    "</a>"
    "<span class='sp'></span>"
    "<span title='settings'>"
    + _icon("<circle cx='12' cy='12' r='3'/>"
            "<path d='M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 "
            "2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 "
            "2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06"
            ".06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.6 15a1.65 1.65 0 "
            "0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 "
            "0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 "
            "4.6 1.65 1.65 0 0 0 10 3.09V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 "
            "1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A"
            "1.65 1.65 0 0 0 19.4 9v0a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 "
            "4h-.09a1.65 1.65 0 0 0-1.51 1z'/>", 19) +
    "</span>"
    "</nav>")


# ---------------------------------------------------------------- tab state
#
# THE TAB IS WHERE YOU LOOK WHEN YOU ARE NOT LOOKING.
#
# A scan takes minutes, so nobody watches it - they switch tabs and come back.
# Everything on the page said "running" to someone already reading it, and
# nothing said anything to someone who was not. This paints the state into the
# favicon and the title, which is the one part of the page a background tab
# still shows: a slow amber pulse while it runs, a steady green dot when it
# lands.
#
# Drawn on a canvas rather than swapped between two files: it is a dozen
# lines, it cannot 404, and it keeps working if the brand icon changes.
# WHY THIS RAN AND DID NOTHING FOR THREE BUILDS.
#
# The script was injected into <head> ABOVE both the <title> tag and the
# brand's own favicon link, and it ran the moment it was parsed. So:
#
#   * `base = document.title` read an EMPTY string, because <title> had not
#     been parsed yet - and the browser then parsed <title> and overwrote
#     whatever the pulse had set. The dot never appeared in the tab label.
#   * it set an icon link, and `brand.HEAD_TAGS` - parsed immediately after -
#     added the real Vici favicon, which won. So the tab kept its normal icon
#     the entire time a scan was running.
#
# Nothing was wrong with the drawing code, which is why it survived review:
# it was correct code running two lines too early. It now waits for the
# document to be parsed, takes the title from the DOM at that point, and
# actively removes the other icon links rather than politely reusing the
# first one it finds.
_TAB_JS = """
<script>(function(){
 var mode=%s, base='', on=true, link=null, src=null, img=null, ready=false;
 // THE DOT SITS ON THE FAVICON, IT DOES NOT REPLACE IT.
 //
 // The first version drew its own navy square, so a running scan swapped the
 // Vici mark for a generic blob - the tab stopped being identifiable at
 // exactly the moment somebody was hunting for it among twenty others. The
 // better thing: keep the icon, put a small badge in the corner.
 // Same trick here - render the real favicon into a canvas, then overlay.
 function draw(alpha){
  var c=document.createElement('canvas'); c.width=c.height=32;
  var x=c.getContext('2d');
  if(ready){ try{ x.drawImage(img,0,0,32,32); }catch(e){ ready=false; } }
  if(!ready){ x.fillStyle='#002D58';
   x.beginPath();
   if(x.roundRect){x.roundRect(0,0,32,32,8);}else{x.rect(0,0,32,32);}
   x.fill(); }
  // Small, bottom-right, with a ring of page-background so it reads as a
  // badge on the icon rather than as part of the artwork.
  var cx=24, cy=24, r=7;
  x.globalAlpha=1; x.fillStyle='#ffffff';
  x.beginPath(); x.arc(cx,cy,r,0,6.2832); x.fill();
  x.globalAlpha=alpha;
  x.fillStyle=(mode==='running')?'#F1B434':'#1E7A45';
  x.beginPath(); x.arc(cx,cy,r-1.8,0,6.2832); x.fill();
  return c.toDataURL('image/png');
 }
 function apply(href){
  if(!link){
   link=document.createElement('link'); link.rel='icon';
   document.head.appendChild(link);
  }
  link.type='image/png'; link.href=href;
 }
 function paint(){
  if(mode==='running'){
   on=!on;
   apply(draw(on?1:0.3));
   document.title=(on?'\u25cf ':'\u25cb ')+base;
  }else{
   apply(draw(1));
   document.title=base;
  }
 }
 // ONCE YOU ARE LOOKING AT THE PAGE, THE DOT HAS DONE ITS JOB.
 //
 // The indicator exists to catch your eye in a background tab. Leaving it
 // pulsing while you are reading the page it points at is just movement in
 // your peripheral vision, so focusing the tab clears it back to the plain
 // favicon and the plain title - and blurring away starts it again.
 var timer=null;
 function stop(){
  if(timer){clearInterval(timer); timer=null;}
  document.title=base;
  var mine=document.querySelectorAll("link[rel~='icon']");
  for(var i=0;i<mine.length;i++){mine[i].parentNode.removeChild(mine[i]);}
  link=null;
  if(src){ var l=document.createElement('link'); l.rel='icon';
   if(src.type){l.type=src.type;} l.href=src.href;
   document.head.appendChild(l); }
 }
 function go(){
  if(document.hasFocus && document.hasFocus()) { stop(); return; }
  if(timer) return;
  paint();
  if(mode==='running') timer=setInterval(paint, 900);
 }
 function start(){
  base=document.title||'';
  var found=document.querySelector("link[rel~='icon']");
  if(found){ src={href:found.href, type:found.type}; }
  window.addEventListener('focus', stop);
  window.addEventListener('blur', go);
  document.addEventListener('visibilitychange', function(){
   if(document.hidden){ go(); } else { stop(); }
  });
  if(src){
   img=new Image();
   img.onload=function(){ready=true; go();};
   img.onerror=function(){ready=false; go();};
   img.src=src.href;
  } else { go(); }
 }
 if(document.readyState==='loading'){
  document.addEventListener('DOMContentLoaded', start);
 }else{ start(); }
})();</script>
"""


def _tab(mode):
    """`running` pulses amber, `done` sits green, anything else is untouched."""
    if mode not in ("running", "done"):
        return ""
    import json as _j
    return _TAB_JS % _j.dumps(mode)


def pdf_view_html(a, kind, tabs):
    """A PDF under the tab bar, in the same card the other tabs use, with Download."""
    src = f"/audits/{e(a['id'])}" + (".pdf" if kind == "pdf" else ".snapshot.pdf")
    body = (f"<div class='ohd'>{tabs.split(chr(60) + 'details class=' + chr(39) + 'csibs', 1)[0]}"
            f"<div class='pcard'><div class='pbar'>"
            f"<a class='btn' href='{src}?dl=1'>"
            f"<svg viewBox='0 0 24 24' width='15' height='15' fill='none' stroke='currentColor' stroke-width='2' stroke-linecap='round' "
            f"stroke-linejoin='round' aria-hidden='true'><path d='M12 3v11'/><path d='m7.5 10.5 4.5 4 4.5-4'/><path d='M4 20h16'/></svg>"
            f"Download</a></div><iframe src='{src}#view=FitH' title='PDF'></iframe></div></div>"
            "<style>.ohd{margin:0 0 16px}.ohd .ctabs{border-radius:16px 16px 0 0;margin:0}"
            ".pcard{background:#fff;border-radius:0 0 16px 16px;box-shadow:var(--shadow);padding:12px 16px 16px}"
            ".pbar{display:flex;justify-content:flex-end;margin:0 0 12px}"
            ".pbar .btn{display:inline-flex;align-items:center;gap:6px}"
            ".pcard iframe{display:block;width:100%;height:calc(100vh - 230px);min-height:520px;border:0;border-radius:12px;background:#F1F2F4}</style>")
    return _shell(f"{a['client_name']} - {'Client PDF' if kind == 'pdf' else 'Snapshot'}", body,
                  heading=a["client_name"],
                  crumbs=[("Site Scanner", "/"), (a["client_name"], f"/audits/{a['id']}"),
                          ("Client PDF" if kind == "pdf" else "Snapshot", None)])


def client_tabs(a: dict, active: str = "report", has_consent: bool = False,
                siblings: list | None = None, consent_only: bool = False) -> str:
    """
    Every report this run produced, and every other run for this client.

    THE PAGE THAT CANNOT BE LEFT.

    A consent-only run opens on the consent page, which was right — and its
    only way out was "Back to the audit", which pointed at a URL that
    redirected straight back to the consent page. A loop. Worse, a client with
    a full audit AND a consent run had no route from one to the other at all:
    Open went to the newest, and the newest was the consent scan.
    #
    Tabs on both pages fix both. The report a run did not produce is not
    offered — a tab that leads to an empty page is the same dead end wearing a
    different label.
    """
    aid = a.get("id") or ""
    tabs = [] if consent_only else [("report", "Full audit", f"/audits/{aid}?view=report")]
    if has_consent:
        tabs.append(("consent", "Consent scan", f"/audits/{aid}/consent"))
    tabs += [("pdf", "Client PDF", f"/audits/{aid}/view/pdf"),
             ("snapshot", "Snapshot", f"/audits/{aid}/view/snapshot")]
    # kiri 1/2: all four are pages now. The PDFs open on a viewer page with a Download button.
    out = ["<div class='ctabs'>"]
    for key, label, href in tabs:
        out.append(f"<a class='ctab{' on' if key == active else ''}' href='{e(href)}'>{e(label)}</a>")
    out.append("</div>")
    # OTHER RUNS, because "the audit we did for them" is usually a different
    # row. A consent-only re-run is a new audit, so the full one it descends
    # from is only reachable through the list — or through this.
    sib = [r for r in (siblings or []) if r.get("id") != aid][:6]
    if sib:
        out.append("<details class='csibs'><summary><svg viewBox='0 0 24 24'><path d='M3 12a9 9 0 1 0 3-6.7L3 8'/>"
                   "<path d='M3 3v5h5'/><path d='M12 7v5l3 2'/></svg>Other runs"
                   f"<b>{len(sib)}</b><svg class='cv' viewBox='0 0 24 24'><path d='m6 9 6 6 6-6'/></svg></summary>"
                   "<div class='csibs-m'>")
        for r in sib:
            _bits = []
            try:
                _o = _json.loads(r.get("options") or "{}") or {}
            except Exception:  # noqa: BLE001
                _o = {}
            _bits.append("consent" if _o.get("run_consent") else "")
            _bits.append("AI" if _o.get("run_aivis") else "")
            _kind = " · ".join(x for x in _bits if x) or "audit"
            out.append(
                f"<a href='/audits/{e(r['id'])}'>{_fmt_when(r.get('created_at'))}"
                f" <span class='k'>{e(_kind)}</span></a>")
        out.append("</div></details>")
    return "".join(out)


# LAUNCHER SKIN (kiri 12/31): the scanner shows as a tab inside the adtini
# launcher, so it wears the launcher's look - Poppins, the launcher palette,
# soft 16px cards, filled inputs, pill buttons. Loaded after every other
# stylesheet on the page, so it wins. Inside the launcher's frame (`html.emb`)
# the rail and build bar go, because the launcher already draws its own.
SKIN = """
:root{--navy:#002D58;--navy-2:#002D58;--blue:#0066B3;--blue-dk:#002D58;--blue-lt:#0066B3;
 --gold:#F1B434;--orange:#F1B434;--plane:#F4F5F7;--surface:#fff;--line:#E3E7EC;--line-2:#EEF1F5;
 --ink:#1A2330;--ink2:#46536A;--muted:#5B6678;--fill:#F1F2F4;--soft:#E0EDF6;--seq:#0066B3;--row-hover:#F6F9FE;
 --rail-bg:#0066B3;--shadow:0 1px 2px rgba(16,24,40,.06),0 8px 24px -4px rgba(16,24,40,.10),0 24px 48px -12px rgba(0,102,179,.10);
 --ease:cubic-bezier(.2,.8,.2,1)}
body{font:14px/1.55 Poppins,-apple-system,"Segoe UI",sans-serif;color:var(--ink);
 background:radial-gradient(1200px 500px at 10% -10%,rgba(0,102,179,.16),transparent 60%),linear-gradient(180deg,#eef3fb 0,#f4f5f7 420px);background-repeat:no-repeat;background-color:#f4f5f7;min-height:100vh}
code{font-size:12px;color:var(--muted)}
a{color:var(--blue)}

/* rail: the launcher's floating blue strip */
.rail{top:8px;bottom:8px;left:8px;width:52px;border-radius:16px;padding:12px 0;
 background:linear-gradient(180deg,#0066B3 0%,#2F6FA8 55%,#3E5A7C 100%);box-shadow:0 8px 24px -8px rgba(0,102,179,.45)}
.rail a,.rail span{width:38px;height:38px;border-radius:12px;color:#E8F0FB}
.rail a:hover{background:rgba(255,255,255,.16)}
.rail .on{background:#fff;color:var(--blue);box-shadow:0 2px 8px rgba(0,0,0,.12)}

/* top bar becomes a page title, like every launcher page */
.topbar{position:static;height:auto;background:transparent!important;border:0!important;box-shadow:none!important;
 padding:26px 34px 2px;margin-left:var(--rail)}
.topbar:after,.topbar .burger{display:none}
/* kiri 1/2: Jost for every header */
h1,h2,h3,h4,h5,.otop-n,.cfold-t,.rcard>h3{font-family:Jost,Poppins,sans-serif!important}
.topbar h1{font:400 30px/1.1 Jost,Poppins,sans-serif;color:var(--navy);letter-spacing:-.02em}
.topbar h1 .spark{display:none}
.pgsub{display:none}
.pgsub{margin:2px 0 0 var(--rail);padding:0 34px;color:var(--muted);font-size:13.5px}
.bstamp{font:500 11px Poppins,sans-serif;color:var(--muted);background:#fff;border-radius:999px;padding:4px 10px;box-shadow:0 1px 2px rgba(16,24,40,.06)}
.crumb{padding:10px 34px 0;font-size:12.5px}
.crumb a{text-decoration:none;color:var(--blue);font-weight:500}
.wrap{padding:18px 34px 70px}

/* headings: small caps label with a hairline after it */
h2{display:flex;align-items:center;gap:12px;font-size:11.5px;letter-spacing:.09em;color:var(--muted);font-weight:600;margin:30px 0 12px}
h2:after{content:"";flex:1;height:1px;background:var(--line)}
h3{color:var(--navy);font-weight:600}

/* cards */
.card,.crow{background:#fff;border:0!important;border-radius:16px;box-shadow:var(--shadow);transition:box-shadow .25s var(--ease),transform .25s var(--ease)}
.card:hover,.crow:hover{box-shadow:0 1px 2px rgba(16,24,40,.06),0 12px 32px -6px rgba(16,24,40,.14),0 28px 56px -12px rgba(0,102,179,.14)}
.crow{margin-bottom:12px}
.cname{color:var(--navy);font-weight:600}
.empty{background:#fff;border-radius:16px;box-shadow:var(--shadow);border:0;color:var(--muted)}

/* stat tiles */
.stats{gap:0;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));background:#fff;border-radius:18px;box-shadow:var(--shadow);padding:6px 0;overflow:hidden}
.curl code{font:12.5px Poppins,sans-serif;color:var(--muted)}
.job b{white-space:nowrap}
.stat{background:transparent;border:0!important;border-left:1px solid var(--line-2)!important;border-radius:0;box-shadow:none!important;padding:12px 22px;transform:none!important}
.stat:first-child{border-left:0!important}
.stat:hover{background:#F8FAFD}
.stat::before{display:none}
.stat .n{color:var(--navy);font-weight:700;font-size:26px;letter-spacing:-.02em}
.stat .k{font-weight:500;letter-spacing:0;text-transform:none;font-size:12.5px;color:var(--muted)}
.stat:has(.n:empty){opacity:1}

/* fields */
label{color:var(--navy);font-weight:600}
input,select,textarea{font-family:inherit;font-size:13px;background:var(--fill)!important;border:1px solid transparent!important;border-radius:10px!important;min-height:41px;color:var(--ink);transition:box-shadow .2s var(--ease),background .2s var(--ease)}
input:focus,select:focus,textarea:focus{background:#fff!important;border-color:#C8D8F2!important;box-shadow:0 0 0 4px rgba(0,102,179,.12)!important;outline:0}
input[type=checkbox],input[type=radio]{min-height:0}
.geobox{background:var(--fill);border:1px solid transparent;border-radius:10px}
.geobox:focus-within{background:#fff;border-color:#C8D8F2;box-shadow:0 0 0 4px rgba(0,102,179,.12)}
.geobox input{background:transparent!important}

/* buttons: pills, primary is the launcher's blue gradient */
button,.btn{font-family:inherit;font-weight:600;border-radius:999px!important;transition:background .2s var(--ease),box-shadow .2s var(--ease),transform .1s var(--ease)}
button:active,.btn:active{transform:translateY(1px)}
button:not(.alt):not(.del):not(.ghost):not(.tg):not([type=button]),.btn:not(.ghost){background:var(--blue);border-color:transparent;color:#fff;
 box-shadow:0 1px 2px rgba(0,102,179,.25),0 4px 12px rgba(0,102,179,.18)}
button:not(.alt):not(.del):not(.ghost):not(.tg):not([type=button]):hover,.btn:not(.ghost):hover{box-shadow:0 2px 4px rgba(0,102,179,.3),0 8px 20px rgba(0,102,179,.25)}
button.alt,.btn.ghost,button[type=button]{background:#fff;border:1px solid var(--line);color:var(--navy)}
button.alt:hover,.btn.ghost:hover,button[type=button]:hover{background:var(--soft);border-color:#C8D8F2}
.del{border-radius:999px}

/* option tiles and chips */
.job{position:relative}
.job input{width:0!important;height:0!important;min-height:0!important}
.job,.ph,.ph--set{border-radius:14px;border-color:var(--line);background:#fff;transition:background .2s var(--ease),border-color .2s var(--ease),box-shadow .2s var(--ease)}
.job:has(input:checked),.ph:has(input:checked),.ph--set:has(input:checked){background:var(--soft);border-color:#9EC1F0;box-shadow:0 0 0 3px rgba(0,102,179,.08)}
.job b,.ph b{color:var(--navy)}
.ph-wrap,.crawlrow{border-radius:14px}
.tg{border-radius:999px;font-weight:500}
.tg.on{background:var(--blue);border-color:var(--blue);color:#fff}
.chip,.spill{border-radius:999px;font-weight:500}

/* report buttons are inline-styled links */
a[href$='.pdf'][style*='inline-block']{border-radius:999px!important;font-weight:600!important}
a[href$='.pdf'][style*='var(--seq)']{background:var(--blue)!important;box-shadow:0 1px 2px rgba(0,102,179,.25),0 4px 12px rgba(0,102,179,.18)}
a[href$='.pdf'][style*='border:1px']{background:#fff}

/* report boxes */
.tile,.hero,div.note{background:#fff;border:0!important;border-radius:16px!important;box-shadow:var(--shadow)}
div.note{border-left:5px solid var(--seq)!important}
.hero{padding:26px 30px}
header{border-bottom-color:var(--line)}
h1{color:var(--navy)}
.sevbar,.meter{border-radius:999px}
.meter>i{border-radius:999px}

/* tables */
table{border-radius:14px;overflow:hidden;box-shadow:var(--shadow);background:#fff;border:0}
th{background:#F7F9FC;color:var(--muted);font-size:11px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;border-color:var(--line-2)}
td{border-color:var(--line-2)}
tr:hover td{background:#F6F9FE}


/* new-audit card: order picker, run bar, tucked-away details */
.scanform{padding:22px 26px}
.opick{position:relative;display:flex;align-items:center;gap:10px;height:46px;padding:0 16px;margin-bottom:16px;border-radius:999px;background:var(--soft);color:var(--blue)}
.opick .ico{width:18px;height:18px;flex:none}
.opick input{flex:1;background:transparent!important;border:0!important;box-shadow:none!important;min-height:0;height:44px;padding:0;font-weight:500;color:var(--navy)}
.opick .ofill{font-size:12px;color:var(--muted);white-space:nowrap}
.olist{display:none;position:absolute;left:0;right:0;top:52px;z-index:30;background:#fff;border-radius:14px;box-shadow:0 12px 32px rgba(16,24,40,.16);padding:6px;max-height:360px;overflow:auto}
.olist.on{display:block}
.olist a{display:flex;flex-direction:column;padding:9px 12px;border-radius:10px;color:var(--ink);text-decoration:none}
.olist a:hover{background:var(--soft);text-decoration:none}
.olist a b{font-weight:600;color:var(--navy)}
.olist a span{font-size:12px;color:var(--muted)}
.olist .onone{padding:10px 12px;color:var(--muted);font-size:13px}
.runbar{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin-top:16px}
.runbar .jobs{gap:8px;flex-wrap:nowrap}
.runbar .job{flex:none;min-width:0;padding:8px 16px 8px 12px;border-radius:999px;gap:8px;font-size:13.5px}
.runbar .job .tick{display:none}
.runbar .job .ico{width:18px;height:18px;color:var(--muted)}
.runbar .job:has(input:checked) .ico{color:var(--blue)}
.runbar .joblet{margin:0;padding:0;background:none;border:0}
.runbar .joblet.on{display:flex}
.ph--ic{width:40px;height:40px;padding:0!important;justify-content:center;border-radius:50%!important}
.ph--ic .tick{display:none}
.ph--ic .ico{width:18px;height:18px;color:var(--muted)}
.ph--ic:has(input:checked) .ico{color:var(--blue)}
.ph--ic:has(input:disabled){opacity:.45}
.gorow{display:flex;align-items:center;gap:10px;margin-left:auto}
.gorow #gonote{display:none}
#gobtn{height:44px;padding:0 26px;font-size:14px}
.more{margin-top:18px;border-top:1px solid var(--line-2);padding-top:12px}
.more summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:10px;font-weight:600;font-size:13px;color:var(--blue)}
.more summary::-webkit-details-marker{display:none}
.more summary:before{content:'';width:7px;height:7px;border-right:2px solid currentColor;border-bottom:2px solid currentColor;transform:rotate(-45deg);transition:transform .2s var(--ease);margin-right:2px}
.more[open] summary:before{transform:rotate(45deg)}
.moresum{font-weight:500;color:var(--muted)}
.more .crawlrow,.more .joblet{margin-top:16px}
/* one height for every field */
.scanform input:not([type=checkbox]):not([type=radio]):not([type=hidden]),.scanform select{height:44px;min-height:44px;padding:0 14px;line-height:44px}
.scanform .geobox{min-height:44px;padding:4px 10px;display:flex;flex-wrap:wrap;align-items:center;gap:6px}
.scanform .geobox input.geoin{height:34px!important;min-height:34px!important;line-height:34px;padding:0 4px;flex:1;min-width:160px}
.scanform .opick input{height:44px}
.scanform label:not(.ph):not(.job){margin-bottom:6px;display:block}
.ph--ic,.runbar .job{display:inline-flex!important;align-items:center}

.sr{position:absolute!important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.icb{width:38px;height:38px;padding:0!important;display:inline-flex!important;align-items:center;justify-content:center;border-radius:50%!important}
.icb .ico{width:17px;height:17px}
.del.icb{color:var(--muted);background:#fff;border:1px solid var(--line)}
.del.icb:hover{color:#C0352B;border-color:#F0C4C0;background:#FFF5F4}
.cact{display:flex;align-items:center;gap:8px}

/* settings used: label over value, only what was set */
.sgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:6px;margin-top:10px;align-items:start}
.sv{background:#f7f9fc;border-radius:10px;padding:7px 11px;min-width:0}
.sv span{display:block;font-size:11px;font-weight:600;color:#98a2b3;letter-spacing:.02em}
.sv b{display:block;font-size:13px;font-weight:500;color:#1d2939;overflow-wrap:anywhere}
/* client cards */
.blk{display:flex;align-items:center;gap:10px;margin-top:12px;padding:8px 8px 8px 14px;border-radius:12px;background:#fff6ea;color:#9a4b0c;font-size:13.5px;font-weight:500}
.blk .mi{width:18px;height:18px;color:#F1B434}
.blk span{flex:1}
.blk .btn.sm{padding:6px 14px;font-size:12.5px;min-height:0;height:auto}
.crow{gap:20px;padding:20px 22px;align-items:center}
.cscore{position:relative}
.cscore[data-band=good]{--seq:#1E7B46}.cscore[data-band=mid]{--seq:#f1b434}.cscore[data-band=bad]{--seq:#A6192E}
.cscore .ring text{font:600 16px Poppins,sans-serif;fill:var(--navy)}
.ctop{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.cname{font-size:17px}
.rate{font-size:11.5px;font-weight:600;padding:2px 9px;border-radius:999px;background:#eef2f7;color:#475467}
.rate[data-band=good]{background:#E3F4EA;color:#1E7B46}.rate[data-band=mid]{background:#FCEED2;color:#8A5A00}.rate[data-band=bad]{background:#F4E3E6;color:#A6192E}
a.curl{display:inline-block;margin-top:2px;font-size:13px;color:var(--muted);text-decoration:none}
a.curl:hover{color:var(--blue)}
.cmeta{gap:14px;margin-top:10px;font-size:13px;color:#475467}
.cmeta .m{display:inline-flex;align-items:center;gap:5px}
.mi{width:15px;height:15px;color:#98a2b3;flex:none}
.cfoot{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.cfoot:empty{display:none}
.cfoot .hist{margin:0}
.cfoot .hist[open]{flex-basis:100%;order:2}
.cfoot .hist summary{display:inline-flex;align-items:center;gap:6px;font-size:12.5px;font-weight:500;color:#475467;background:#f2f4f7;padding:5px 11px;border-radius:999px;transition:background .15s,color .15s}
.cfoot .hist summary:hover,.cfoot .hist[open] summary{background:#e8f0fb;color:var(--blue)}
.cfoot .hist summary .mi{width:14px;height:14px;color:currentColor}
.cfoot .hist summary:before,.cfoot .hist[open] summary:before{content:none}
.cfoot .hist table{margin-top:10px}

/* status cards, same as the Creative Library */
.tiers{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-top:6px}
.tier{position:relative;overflow:hidden;background:#fff;border-radius:12px;padding:10px 16px;font-size:13px;color:var(--muted);font-weight:500;box-shadow:0 1px 2px rgba(16,24,40,.05),0 4px 14px -6px rgba(16,24,40,.10);transition:box-shadow .2s var(--ease),transform .2s var(--ease)}
.tier b{display:block;font-size:22px;line-height:1.25;font-weight:600;color:var(--ink)}
.tier>svg{position:absolute;right:-5px;bottom:-9px;width:56px;height:56px;stroke:#667084;stroke-width:1.3;stroke-linejoin:round;stroke-linecap:round;opacity:.3;transform:rotate(-12deg);transition:.25s var(--ease)}
.tier:hover{box-shadow:0 6px 16px -10px var(--tc),0 1px 2px rgba(16,24,40,.05)}
.tier:hover>svg{stroke:var(--tc);opacity:.8;transform:translate(-4px,-5px)}

/* inside the launcher: no second rail, no build bar */
html.emb .rail,html.emb .bstamp{display:none}
html.emb .topbar,html.emb .crumb,html.emb .wrap,html.emb .pgsub{margin-left:0}
html.emb .topbar,html.emb .pgsub,html.emb .crumb:empty{display:none}
html.emb .wrap{padding:8px 24px 60px}
html.emb,html.emb body{background:transparent!important}
html.emb .wrap:not(:has(.hero2)){max-width:1320px;margin:0 auto}

/* main page, 1/1: filters, one-bar scan, slim client rows */
button:not(.alt):not(.del):not(.ghost):not(.tg):not([type=button]):hover,.btn:not(.ghost):hover{background:var(--navy)}
.tier.tf{cursor:pointer;user-select:none}
.tier.on{box-shadow:inset 0 0 0 1.5px var(--navy),0 4px 14px -6px rgba(16,24,40,.12)}
.tiers{margin-bottom:16px}
.scanform{padding:12px 14px;margin-bottom:16px}
.scanform .opick{margin-bottom:0;padding:0 6px 0 16px}
.scanform.open .opick{margin-bottom:16px}
.scanform:not(.open) .scanrest{display:none}
#scantg{width:34px;height:34px;background:transparent!important;border:0!important;color:var(--blue);box-shadow:none}
#scantg:hover,.scanform.open #scantg{background:#fff!important}
.clist{padding:0;overflow:visible}
.lhead{padding:12px 14px;border-bottom:1px solid var(--line-2)}
.lsearch{display:flex;align-items:center;gap:10px;height:40px;padding:0 14px;border-radius:999px;background:var(--fill);color:var(--muted)}
.lsearch .ico{width:16px;height:16px;flex:none}
.lsearch input{flex:1;background:transparent!important;border:0!important;box-shadow:none!important;min-height:0!important;height:38px;padding:0}
.clist .crow{display:grid;grid-template-columns:44px minmax(170px,1.1fr) minmax(0,2fr) 92px auto;gap:18px;align-items:center;padding:12px 18px;margin:0;border-radius:0;box-shadow:none;background:transparent;border-bottom:1px solid var(--line-2)!important}
.clist .crow:last-child{border-bottom:0!important}
.clist .crow:hover{box-shadow:none;background:var(--row-hover)}
.clist .crow[hidden]{display:none!important}
.clist .cmain{min-width:0}
.clist .ctop{gap:8px;flex-wrap:nowrap}
.clist .cname{font-size:15px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-decoration:none}
.clist a.curl{font-size:12.5px;margin:0}
.clist .rate{font-size:11px;padding:1px 8px;white-space:nowrap}
.delta{font-size:11px;font-weight:700;padding:1px 7px;border-radius:999px;white-space:nowrap;cursor:default}
.delta.up{background:#E3F4EA;color:#1E7B46}.delta.dn{background:#F4E3E6;color:#A6192E}
.cmid{min-width:0}
.cfix{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--ink2);min-width:0}
.cfix .ico{width:15px;height:15px;flex:none;color:var(--gold)}
.cfix span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.clist .blk{margin:0;padding:5px 6px 5px 12px;font-size:13px}
.cwhen{font-size:12.5px;color:var(--muted);white-space:nowrap;text-align:right}
.clist .cact{gap:6px}
.clist .cact .btn{height:34px;padding:0 18px;font-size:13px;display:inline-flex;align-items:center}
.clist .icb{width:34px;height:34px}
.dots{position:relative}
.dots summary{list-style:none;cursor:pointer;color:var(--muted);background:#fff;border:1px solid var(--line)}
.dots summary::-webkit-details-marker{display:none}
.dots summary:hover,.dots[open] summary{background:var(--soft);color:var(--blue);border-color:#C8D8F2}
.dmenu{position:absolute;right:0;top:40px;z-index:40;min-width:190px;display:flex;flex-direction:column;background:#fff;border-radius:12px;box-shadow:0 12px 32px rgba(16,24,40,.16);padding:6px}
.dmenu form{margin:0}
.dmenu a,.dmenu button{display:flex!important;align-items:center;gap:10px;width:100%;padding:8px 12px!important;border:0!important;background:none!important;box-shadow:none!important;border-radius:8px!important;color:var(--ink)!important;font:500 13px Poppins,sans-serif;text-decoration:none;min-height:0;height:auto;text-align:left;cursor:pointer}
.dmenu a:hover,.dmenu button:hover{background:var(--fill)!important}
.dmenu .ico{width:16px;height:16px;color:var(--muted)}
.dmenu .dz,.dmenu .dz .ico{color:#A6192E!important}
.clist .dots,.clist .cx{opacity:0;transition:opacity .15s}
.clist .crow:hover .dots,.clist .crow:hover .cx,.clist .crow:focus-within .dots,.clist .crow:focus-within .cx,.clist .crow.open .cx,.dots[open]{opacity:1}
.cx{color:var(--muted)}
.cx .ico{transition:transform .2s var(--ease)}
.crow.open .cx .ico{transform:rotate(180deg)}
.clist .cfoot{grid-column:2/-1;display:none;margin:0}
.clist .crow.open .cfoot{display:flex}
.clist .empty{box-shadow:none;border-radius:0;margin:0}

/* 1/2: no panel behind the consent settings; products and states as chips */
.more .joblet{background:none;border:0;padding:0;border-radius:0}
.pickbox{margin-top:6px}
.pksum{display:flex;align-items:center;gap:8px;flex-wrap:wrap;min-height:36px}
.pkchips{display:flex;flex-wrap:wrap;gap:6px}
.pkc{display:inline-flex;align-items:center;height:28px;padding:0 12px;border-radius:999px;background:var(--soft);color:var(--navy);font-size:12.5px;font-weight:600}
.pknone{font-size:13px;color:var(--muted)}
.pkedit{width:30px;height:30px;min-height:0;padding:0!important;display:inline-flex!important;align-items:center;justify-content:center;border-radius:50%!important;background:#fff!important;border:1px solid var(--line)!important;color:var(--muted)!important;box-shadow:none!important}
.pkedit:hover,.pickbox.open .pkedit{background:var(--soft)!important;color:var(--blue)!important;border-color:#C8D8F2!important}
.pkedit .ico{width:14px;height:14px}
.pickbox .tgrow{display:none;margin-top:10px}
.pickbox.open .tgrow{display:flex}

/* 1/2: one type-ahead per Google property */
.combo{position:relative}
.combo .pfilter{display:block;margin:0;height:44px;padding:0 14px}
.combo .pfilter:focus{outline:0}
.combo .olist{top:48px}
.combo .olist a.on{background:var(--soft)}
.combo .olist a b{font-weight:500}
#gscsel,#ga4sel,#gtmsel{display:none}

/* 1/2: tiles match the Categories page: white pill, tinted icon circle, light number */
.hero2{margin:0 0 16px}
.hero2 .hsub{color:var(--muted);font-size:13px;margin:0 0 18px}
.hero2 .tiers{display:flex;flex-wrap:wrap;gap:12px;margin:0 0 16px}
.hero2 .tier{flex:1 1 200px;display:flex;align-items:center;gap:8px;padding:8px 14px 8px 12px;border-radius:16px;background:#fff;border:1px solid var(--line);box-shadow:0 1px 2px rgba(16,24,40,.05);overflow:visible;color:var(--navy);font-weight:600;font-size:13px}
.hero2 .tier>svg{position:static;order:0;flex:none;width:32px;height:32px;padding:7px;box-sizing:border-box;border-radius:50%;background:color-mix(in srgb,var(--tc) 16%,#fff);stroke:color-mix(in srgb,var(--tc) 80%,var(--navy));stroke-width:1.7;opacity:1;transform:none;transition:.2s}
.hero2 .tier b{order:1;display:inline;font:300 25px/1 Jost,Poppins,sans-serif;color:var(--navy)}
.hero2 .tier span{order:2;white-space:nowrap}
.hero2 .tier:hover{border-color:var(--line);box-shadow:0 1px 2px rgba(16,24,40,.05)}
.hero2 .tier:hover>svg{opacity:1;transform:rotate(-10deg) scale(1.1)}
.hero2 .tier.on{border-color:var(--tc);background:color-mix(in srgb,var(--tc) 8%,#fff);box-shadow:none}
.hero2 .tier.on>svg{background:var(--tc);stroke:#fff}
.hero2 .scanform{background:#fff;border-radius:16px;box-shadow:var(--shadow);padding:12px 18px;margin:0}
.hero2 .scanform:hover{box-shadow:var(--shadow)}
.hero2 .opick{height:38px;background:#F1F2F4;color:var(--muted);border:0;box-shadow:none;padding:0 6px 0 14px}
.hero2 .opick input{height:36px}
.hero2 .opick:focus-within{box-shadow:0 0 0 2px var(--blue)}
.hero2 .scanform.open .opick{margin-bottom:12px}
.hero2 .scanrest{background:transparent;border-radius:0;padding:6px 0 4px;box-shadow:none}
.hero2 .olist{top:44px}
.minis{display:flex;gap:12px;align-items:center}
.mini{display:inline-flex;align-items:center;gap:5px;font-size:11.5px;color:var(--muted);cursor:default}
.mini i{font-style:normal}
.mini .ring text{font:600 9px Poppins,sans-serif;fill:var(--navy)}
.mini[data-band=good]{--seq:#1E7B46}.mini[data-band=mid]{--seq:#F1B434}.mini[data-band=bad]{--seq:#A6192E}
.mtop{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.cmid .cfix{margin-top:6px}
.cnt{display:inline-flex;align-items:center;gap:5px;font-size:12px;font-weight:700;padding:2px 9px;border-radius:999px;cursor:default}
.cnt:before{content:"";width:7px;height:7px;border-radius:50%;background:currentColor}
.cnt.cerr{background:#F4E3E6;color:#A6192E}.cnt.cwarn{background:#FCEED2;color:#8A5A00}
.spark{color:var(--blue);flex:none;cursor:default}
.live{display:flex;flex-direction:column;gap:6px;max-width:360px}
.live span{display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--muted)}
.lbar{height:6px;border-radius:999px;background:var(--fill);overflow:hidden;position:relative}
.lbar i{display:block;height:100%;border-radius:999px;background:linear-gradient(90deg,#0066B3,#4D9AE8,#0066B3);background-size:200% 100%;animation:lbar 1.6s linear infinite}
.lbar.indet i{width:30%!important;animation:lbarx 1.4s ease-in-out infinite}
@keyframes lbar{to{background-position:-200% 0}}
@keyframes lbarx{0%{margin-left:-30%}100%{margin-left:100%}}
"""


def _shell(title, body, refresh=None, heading=None, crumbs=None, tab=None,
           extra_css="", sub=""):
    """
    adtini chrome: fixed navy rail, white top bar, breadcrumb, content.

    The rail is decorative here — this app has two screens — but it is what
    makes the tool read as part of adtini rather than a separate site opened
    in a new tab, which is the whole point of the exercise.
    """
    # A META REFRESH DOES NOT CARE WHAT YOU ARE DOING.
    #
    # The dashboard reloads every 8 seconds while any run is in flight, and
    # the new-audit form is on the dashboard - so typing a client name with a
    # scan running meant watching the page blink and the field empty itself
    # every eight seconds. There is no way to cancel a meta refresh.
    #
    # A timer can be canceled, so it is a timer now: same interval, same
    # behavior on an idle page, but it holds off while anything on the page
    # is focused or has been typed into, and gets out of the way of a form
    # somebody is filling in. `data-refresh` is what the audit status page
    # (which has no form) still reloads on.
    r = ""
    if refresh:
        r = (f"<script>(function(){{var S={int(refresh)}*1000;"
             "function busy(){"
             "var a=document.activeElement;"
             "if(a&&/^(INPUT|SELECT|TEXTAREA)$/.test(a.tagName))return true;"
             "var f=document.querySelectorAll("
             "'form input[type=text],form input:not([type]),"
             "form input[type=number],form textarea');"
             "for(var i=0;i<f.length;i++){"
             "if(f[i].value&&f[i].value!==f[i].defaultValue)return true;}"
             "return false;}"
             "setInterval(function(){if(!busy())location.reload();},S);"
             "})();</script>")
    trail = ""
    if crumbs:
        parts = []
        for label, href in crumbs:
            parts.append(f"<a href='{href}'>{e(label)}</a>" if href
                         else f"<span>{e(label)}</span>")
        trail = f"<div class='crumb'>{' &rsaquo; '.join(parts)}</div>"
    return (f"<!doctype html><html><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'>{r}"
            f"{_tab(tab)}"
            f"{HEAD}"
            "<script>if(window.top!==window.self)document.documentElement.className+=' emb'</script>"
            "<link rel='preconnect' href='https://fonts.googleapis.com'>"
            "<link href='https://fonts.googleapis.com/css2?family=Jost:wght@300;400;500;600&family=Poppins:wght@400;500;600;700&display=swap' rel='stylesheet'>"
            f"<title>{e(title)}</title><style>{CSS}</style>"
            # AFTER the shell's, so a page that brings its own stylesheet wins
            # for its own content. The chrome — rail, topbar, breadcrumb,
            # tabs — is stripped from it by the caller, so the frame stays the
            # frame no matter which page is inside it.
            + (f"<style>{extra_css}</style>" if extra_css else "")
            + f"<style>{SKIN}</style>"
            + "</head>"
            f"<body class='viz-root'>{RAIL}"
            f"<header class='topbar'><span class='burger'>\u2630</span>"
            f"<h1>{e(heading or title)}{'<span class=spark>✦</span>' if sub else ''}</h1>"
            # THE BUILD, WHERE IT IS ALWAYS VISIBLE.
            #
            # "Vici Media ●" was our own name and a dot that did nothing, on
            # every page, in the one corner people already look at. The build
            # is the thing actually worth having there: deploying and then
            # reading a stale page is an easy mistake to make and a hard one
            # to spot, because the report looks plausible either way. Quiet
            # enough to ignore, present enough to check.
            f"<div class='right'><span class='bstamp' "
            f"title='Build running on this server'>{e(version.label())}"
            f"</span></div></header>"
            + (f"<div class='pgsub'>{e(sub)}</div>" if sub else "")
            + f"{trail}<div class='wrap'>{body}</div>{TIP_JS}</body></html>")


# ONE BUBBLE ON THE BODY, MOVED BY SCRIPT.
#
# Delegated from the document, so it covers every [data-tip] on every page
# including ones rendered after load. It reads the marker's position from
# getBoundingClientRect and places the bubble in FIXED coordinates, which is
# what makes it immune to the scroll containers that broke the CSS version:
# a fixed element is positioned against the viewport, not against whichever
# ancestor happens to scroll.
#
# Above the marker when there is room, below it when there is not, and always
# clamped inside the viewport — the old bubble hung off the left edge for
# every marker in a first column, which is exactly where the form's are.
TIP_JS = """<div id='tipbox' role='tooltip' aria-hidden='true'></div>
<script>(function(){
  var box = document.getElementById('tipbox'), cur = null;
  function place(el){
    var t = el.getAttribute('data-tip'); if (!t) return;
    box.textContent = t; box.classList.add('on');
    box.setAttribute('aria-hidden', 'false');
    var r = el.getBoundingClientRect(), b = box.getBoundingClientRect();
    var left = Math.min(Math.max(8, r.left - 10),
                        window.innerWidth - b.width - 8);
    var top = r.top - b.height - 8;
    if (top < 8) { top = r.bottom + 8; }   // no room above: go below
    box.style.left = left + 'px'; box.style.top = top + 'px';
    cur = el;
  }
  function hide(){
    cur = null; box.classList.remove('on');
    box.setAttribute('aria-hidden', 'true');
  }
  document.addEventListener('mouseover', function(ev){
    var el = ev.target.closest && ev.target.closest('[data-tip]');
    if (el) { if (el !== cur) place(el); } else if (cur) { hide(); }
  });
  document.addEventListener('focusin', function(ev){
    var el = ev.target.closest && ev.target.closest('[data-tip]');
    if (el) place(el); else hide();
  });
  document.addEventListener('focusout', hide);
  // A bubble left behind by a scroll points at nothing.
  window.addEventListener('scroll', function(){ if (cur) hide(); }, true);
  document.addEventListener('keydown', function(ev){
    if (ev.key === 'Escape') hide();
  });
})();</script>"""


def _stalled(a) -> bool:
    """
    Has this run stopped responding?

    One rule, used by the dashboard tiles, the client cards and the audit
    page. It lived only on the audit page before, which meant the dashboard
    counted a dead run as in flight indefinitely and the only way to find out
    was to click into it.

    A run with NO heartbeat at all is from before heartbeats existed, so a
    missing value means "unknown" and never "dead".
    """
    import time as _t
    if a.get("status") not in ("queued", "crawling", "checking", "scoring"):
        return False
    hb = a.get("heartbeat_at")
    return bool(hb) and (_t.time() - float(hb)) > STALE_AFTER_S


def _fmt_when(ts):
    import time as _t
    if not ts:
        return "—"
    return _t.strftime("%m/%d/%Y %H:%M", _t.localtime(ts))


def _fmt_day(ts):
    import time as _t
    if not ts:
        return "-"
    lt = _t.localtime(ts)
    return _t.strftime("%b %-d" + (", %Y" if lt.tm_year != _t.localtime().tm_year else ""), lt)


def _host(u):
    from urllib.parse import urlparse
    h = urlparse(u or "").netloc or (u or "")
    return h[4:] if h.startswith("www.") else h


def _band(score):
    if score is None:
        return "none"
    return "good" if score >= 75 else "mid" if score >= 40 else "bad"  # rating cut-offs


def _ico(d):
    return ("<svg class='mi' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' "
            f"stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'>{d}</svg>")


_MI = {
    "chk": _ico("<path d='M4 12.5l5 5L20 6.5'/>"),
    "pg": _ico("<path d='M14 3H6v18h12V7z'/><path d='M14 3v4h4'/>"),
    "cal": _ico("<rect x='3.5' y='5' width='17' height='15' rx='2.5'/><path d='M3.5 10h17M8 3v4M16 3v4'/>"),
    "gear": _ico("<circle cx='12' cy='12' r='3'/><path d='M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1'/>"),
    "shield": _ico("<path d='M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z'/><path d='M12 8v4.5M12 15.8v.1'/>"),
    "hist": _ico("<path d='M3.5 12a8.5 8.5 0 1 0 2.5-6L3.5 8.5'/><path d='M3.5 4v4.5H8M12 7.5V12l3 2'/>"),
}


def _del_form(audit_id, label="Delete", confirm="Delete this audit?"):
    return (f"<form method='post' action='/audits/{audit_id}/delete' "
            f"style='display:inline' onsubmit=\"return confirm('{confirm}')\">"
            f"<button class='del icb' type='submit' data-tip='{label}' aria-label='{label}'>"
            f"<svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13'/></svg></button></form>")


# ---------------------------------------------------------------------------
# WHAT A RUN WAS ASKED TO DO, as one flat dict.
#
# At module level rather than nested inside the dashboard because it is now
# the single definition of "the settings" for three readers: the panel that
# shows them, the button that replays them, and the tests that guard against
# a field being added to the form and forgotten here — which has happened
# four times and cost a phase each time.
# ---------------------------------------------------------------------------
def settings_of(a):
    """
    The intake that is NOT recoverable from the crawl: vertical, markets,
    conversion, page cap, and any hand-picked GA4 / Search Console
    property. Someone re-auditing a client was reading these off an old
    report and retyping them, which is how a re-run silently loses the
    property you picked last month.
    """
    o = a.get("options") or {}
    for _ in range(2):
        if isinstance(o, str):
            try: o = _json.loads(o)
            except Exception: o = {}
    return {
        "target_url": a.get("target_url") or "",
        "client_name": a.get("client_name") or "",
        "vertical": a.get("vertical") or "",
        "max_pages": o.get("max_pages") or 150,
        "primary_markets": o.get("primary_markets") or "",
        "primary_conversion": o.get("primary_conversion") or "",
        "partner": o.get("partner") or "",
        "gsc_property": o.get("gsc_property") or "",
        "ga4_property_id": o.get("ga4_property_id") or "",
        "gtm_container": o.get("gtm_container") or "",
        # THE TWO FIELDS THAT WERE NOT SAVING.
        #
        # They were never in this dict, so "Settings used" never showed
        # them and the prefill button never restored them. Every re-run
        # started with a blank industry and blank states — and a blank
        # states box means no state requirement is checked at all, so the
        # cost of forgetting was a silently thinner audit rather than a
        # visible gap.
        "consent_states": " ".join(o.get("consent_states") or []),
        "consent_industries": ", ".join(o.get("consent_industries") or []),
        # Added to the form in ‑39 and never added here — so they were
        # stored on the audit, invisible in "Settings used", and lost by
        # the prefill. The same omission that cost states and industries
        # five builds, repeated on three more fields two builds later.
        "consent_products": ", ".join(o.get("consent_products") or []),
        "conversion_urls": " ".join(o.get("conversion_urls") or []),
        "implementation": o.get("implementation") or "",
        "render_js": bool(o.get("render_js")),
        "browser_ua": bool(o.get("user_agent")),
        # THE PHASES. THE THIRD TIME THIS EXACT OMISSION HAS SHIPPED.
        #
        # Twice already a field was added to the form and never added to
        # this dict, so "Settings used" did not show it and "Run again"
        # silently reverted it - see the two notes above. The phase
        # checkboxes made it three, and this one is the most expensive:
        # the operator ticked "Ask the AI assistants", pressed Run again on
        # a later run, and got a report with no AI section and a panel
        # saying the phase was "not requested". They had requested it. The
        # button un-ticked it on the way past.
        #
        # Opt-in phases (AI, reputation, consent) read as their own key.
        # The three opt-OUT ones are stored inverted - `skip_judgment` is
        # what gets written - so they are flipped back here, and an ABSENT
        # skip key means the phase ran, which is why the default is True.
        # THE JOB, NOT JUST THE PHASES INSIDE IT.
        #
        # "What to run" is two checkboxes above the phase list, and this
        # dict knew about the phases but not about them — so Run again on
        # a consent-only run came back with Full audit ticked, because
        # that is the form's default and nothing had overridden it. The
        # operator either noticed and un-ticked it, or got a 150-page
        # crawl they did not ask for.
        #
        # A consent-only run is stored as `quick: "consent"`, which is the
        # authority on which job ran. The phase keys underneath it are all
        # forced off by that path and cannot answer the question.
        "do_audit": str(o.get("quick") or "") != "consent",
        "run_aivis": bool(o.get("run_aivis")),
        "run_reputation": bool(o.get("run_reputation")),
        "run_consent": bool(o.get("run_consent")),
        "run_judgment": not o.get("skip_judgment"),
        "run_collectors": not o.get("skip_collectors"),
        "run_screenshots": not o.get("skip_screenshots"),
        "reuse_crawl": bool(o.get("reuse_crawl")),
    }


_DASH_JS = "\nvar LF = 'all';\nfunction lApply() {\n  var q = (document.getElementById('lq').value || '').trim().toLowerCase(), n = 0;\n  document.querySelectorAll('#crows .crow').forEach(function (r) {\n    var ok = (LF === 'all' || r.dataset.k === LF) && (!q || r.dataset.q.indexOf(q) >= 0);\n    r.hidden = !ok; if (ok) n++;\n  });\n  document.getElementById('lnone').hidden = n > 0 || !document.querySelector('#crows .crow');\n}\nfunction lFilter() { lApply(); }\nfunction histLoad(d) {\n  if (!d.open || d.dataset.done) return;\n  d.dataset.done = 1;\n  fetch('/clients/' + encodeURIComponent(d.dataset.key) + '/history', {credentials: 'same-origin'})\n    .then(function (r) { return r.ok ? r.text() : Promise.reject(); })\n    .then(function (t) { d.querySelector('.hload').outerHTML = t; })\n    .catch(function () { d.dataset.done = ''; d.querySelector('.hload').textContent = \"Couldn't load. Close and open to retry.\"; });\n}\ndocument.addEventListener('click', function (ev) {\n  document.querySelectorAll('details.dots[open]').forEach(function (d) { if (!d.contains(ev.target)) d.open = false; });\n});\nfunction tFilter(el) {\n  LF = el.classList.contains('on') && el.dataset.f !== 'all' ? 'all' : el.dataset.f;\n  document.querySelectorAll('.tier.tf').forEach(function (t) {\n    var on = t.dataset.f === LF; t.classList.toggle('on', on); t.setAttribute('aria-pressed', on);\n  });\n  lApply();\n}\ndocument.querySelectorAll('.tier.tf').forEach(function (t) {\n  t.addEventListener('keydown', function (ev) { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); tFilter(t); } });\n});\nfunction scanOpen(toggle) {\n  var c = document.getElementById('scanform');\n  if (toggle && c.classList.contains('open')) { c.classList.remove('open'); return; }\n  c.classList.add('open');\n  var cn = document.getElementById('cname');\n  if (cn && !cn.value) cn.focus();\n}\n(function () {\n  var oq = document.getElementById('oq');\n  if (!oq) return;\n  oq.addEventListener('keydown', function (ev) {\n    if (ev.key !== 'Enter') return;\n    ev.preventDefault();\n    var first = document.querySelector('#olist a[data-i]');\n    if (first && typeof ORDERS !== 'undefined' && ORDERS.length) { oPick(ORDERS[+first.dataset.i]); return; }\n    var v = oq.value.trim();\n    if (/\\./.test(v) && !/\\s/.test(v)) {\n      var u = /^https?:\\/\\//i.test(v) ? v : 'https://' + v;\n      document.getElementById('turl').value = u;\n      var cn = document.getElementById('cname');\n      if (cn && !cn.value) {\n        try { cn.value = new URL(u).hostname.replace(/^www\\./, ''); } catch (e) {}\n      }\n      oq.value = '';\n      document.getElementById('olist').classList.remove('on');\n      if (typeof accessAuto === 'function') accessAuto();\n    } else if (v) {\n      document.getElementById('cname').value = v; oq.value = '';\n      document.getElementById('olist').classList.remove('on');\n    }\n    scanOpen();\n  });\n})();\n" + '\nfunction pkRender(box) {\n  var on = [];\n  box.querySelectorAll(\'.tg\').forEach(function (b) {\n    if (b.classList.contains(\'on\') || b.classList.contains(\'auto\')) on.push(b.textContent.trim());\n  });\n  box.querySelector(\'.pkchips\').innerHTML = on.length\n    ? on.map(function (t) { return "<span class=\'pkc\'>" + t.replace(/[&<>]/g, \'\') + "</span>"; }).join(\'\')\n    : "<span class=\'pknone\'>None</span>";\n}\ndocument.querySelectorAll(\'.pickbox\').forEach(function (box) {\n  pkRender(box);\n  new MutationObserver(function () { pkRender(box); })\n    .observe(box.querySelector(\'.tgrow\'), {subtree: true, attributes: true, attributeFilter: [\'class\']});\n});\nfunction cleanClient(c) { return String(c || \'\').replace(/^\\s*\\d+\\s*-\\s*/, \'\').trim(); }\nwindow.addEventListener(\'message\', function (ev) {\n  if (ev.source !== window.parent || !ev.data || ev.data.type !== \'scanner:detail\') return;\n  var d = ev.data.detail || {};\n  var tu = document.getElementById(\'turl\');\n  if (d.url && tu && !tu.value) { var u = d.url; if (!/^https?:\\/\\//i.test(u)) u = \'https://\' + u; tu.value = u; }\n  if (d.industry && typeof indAdd === \'function\' && !INDS.length) indAdd(d.industry);\n  if (d.geo && typeof geoAdd === \'function\' && !MARKETS.length) geoAdd(d.geo);\n  if (d.conversions && d.conversions.length && typeof cvAdd === \'function\' && !CONVS.length) cvAdd(d.conversions.join(\'\\n\'));\n  if (typeof moreSum === \'function\') moreSum();\n  if (typeof accessAuto === \'function\') accessAuto();\n  var f = document.getElementById(\'ofill\'); if (f) f.textContent = \'Filled from the order\';\n});\n'


def history_html(g):
    """A client's earlier runs, fetched when its row's history is opened."""
    rows = "".join(
        f"<tr><td class='hw'>{_fmt_when(h.get('created_at'))}</td>"
        f"<td><a href='/audits/{h['id']}'>{e(h['status'])}</a></td>"
        f"<td class='num'>{h['overall_score'] if h['overall_score'] is not None else '—'}</td>"
        f"<td class='num'>{e(h.get('coverage') or '—')}</td>"
        f"<td class='num'>{h.get('pages_crawled') or '—'}</td>"
        f"<td style='text-align:right'>"
        f"<button class='del' type='button' style='margin-right:6px' "
        f"data-prefill=\"{_h.escape(_json.dumps(settings_of(h)), quote=True)}\" "
        f"onclick='prefill(this)'>Run again</button>"
        f"{_del_form(h['id'], 'Delete')}</td></tr>"
        for h in g["history"])
    n = len(g["history"])
    return (f"<table class='sub'>{rows}</table>"
            f"<form method='post' action='/clients/{e(g['key'])}/prune' "
            f"onsubmit=\"return confirm('Delete {n} older "
            f"run(s) for {e(g['client'])}? The newest is kept.')\">"
            f"<button class='del wide' type='submit'>Keep newest, delete "
            f"the other {n}</button></form>")


def dashboard_html(audits, principal, queue_depth, caps=None):
    """
    Grouped by CLIENT, not one row per run.

    Testing a crawler against a single site produces six rows of the same
    client in an afternoon, which buries every other client in the list. The
    unit of this page is now the client: newest run on the headline row, older
    runs folded underneath, and a one-click way to drop the rest.
    """
    from . import db
    groups = db.group_by_client(audits)

    import json as _json

    _settings = settings_of

    def _settings_panel(a):
        st = _settings(a)
        # Vertical and Primary conversion came off the form in ‑41. Listing
        # them here as settings "used" implied they could be changed, on a
        # panel whose whole job is to be copied back into a form that no
        # longer has them.
        # Only what was actually set. Blank, "auto" and "no" rows are noise
        # (kiri 1/1: "simplify, clean").
        phases = ", ".join(
            n for n, on in (("Read and judge", st["run_judgment"]),
                            ("Collectors", st["run_collectors"]),
                            ("Screenshots", st["run_screenshots"]),
                            ("AI assistants", st["run_aivis"]),
                            ("Consent", st["run_consent"]),
                            ("Reputation", st["run_reputation"]))
            if on) or "None"
        shown = [("Phases", phases),
                 ("Pages", st["max_pages"]),
                 ("Geo", st["primary_markets"]),
                 ("Partner", st["partner"]),
                 ("Industry", st["consent_industries"]),
                 ("Products", st["consent_products"]),
                 ("Conversion pages", st["conversion_urls"]),
                 ("Tags", st["implementation"]),
                 ("Search Console", st["gsc_property"]),
                 ("GA4", st["ga4_property_id"]),
                 ("Tag Manager", st["gtm_container"]),
                 ("Consent states", st["consent_states"]),
                 ("Render JavaScript", "Yes" if st["render_js"] else ""),
                 ("Browser user-agent", "Yes" if st["browser_ua"] else "")]
        cells = "".join(
            f"<div class='sv'><span>{e(k)}</span><b>{e(v)}</b></div>"
            for k, v in shown if str(v or "").strip() not in ("", "—", "auto"))
        return (f"<details class='hist'><summary>{_MI['gear']}Settings used</summary>"
                f"<div class='sgrid'>{cells}</div></details>")

    # ---- top fix per client ----------------------------------------------
    # The one line worth reading before opening the report: the worst failing
    # checkpoint on the newest finished run.
    try:
        _cat = db.catalog()
        from engine.scoring import top_issues as _top_issues
    except Exception:  # noqa: BLE001
        _cat, _top_issues = {}, None

    def _insights(a):
        """(top fix, errors, warnings) for a finished run. Errors are failing
        Critical/High checks, warnings the other failing ones."""
        if not _top_issues or a["status"] != "ready":
            return "", 0, 0
        try:
            f = db.get_findings(a["id"])
            t = _top_issues(f, _cat, 1)
        except Exception:  # noqa: BLE001
            return "", 0, 0
        bad = [x for c, x in f.items() if c in _cat and x["status"] in ("Fail", "Not Implemented", "Warning")]
        errs = sum(1 for x in bad if x["severity"] in ("Critical", "High"))
        return ((_cat.get(t[0][0]) or {}).get("checkpoint", "") if t else "",
                errs, len(bad) - errs)

    # Four scores in the Lighthouse style, averaged from the report's sections.
    _CATS = (("SEO", ("TECH", "URL", "CANON", "ONP", "MOB", "SCHEMA", "HTML", "INTL", "SEC")),
             ("AI search", ("GEO", "EEAT")), ("Speed", ("PERF",)), ("Consent", ("CONS",)))

    def _cats(a):
        if a["status"] != "ready":
            return ""
        try:
            secs = db.get_scores(a["id"])["sections"]
        except Exception:  # noqa: BLE001
            return ""
        out = []
        for name, codes in _CATS:
            v = [secs[c]["score"] for c in codes if c in secs and secs[c]["score"] is not None]
            sc = round(sum(v) / len(v)) if v else None
            out.append(f"<span class='mini' data-band='{_band(sc)}' data-tip='{name}: {sc if sc is not None else 'not scored'}'>"
                       f"{_ring(sc, 26, 3)}<i>{name}</i></span>")
        return "<div class='minis'>" + "".join(out) + "</div>"

    def _spark(g):
        pts = [h["overall_score"] for h in reversed(g["history"]) if h.get("overall_score") is not None]
        if g["latest"]["overall_score"] is not None:
            pts.append(g["latest"]["overall_score"])
        if len(pts) < 2:
            return ""
        pts = pts[-8:]
        w, hgt = 44, 16
        lo, hi = min(pts), max(pts)
        rng = max(hi - lo, 10)
        xy = " ".join(f"{round(i * w / (len(pts) - 1), 1)},{round(hgt - 2 - ((v - lo) / rng) * (hgt - 4), 1)}"
                      for i, v in enumerate(pts))
        return (f"<svg class='spark' width='{w}' height='{hgt}' viewBox='0 0 {w} {hgt}' data-tip='Last {len(pts)} scores'>"
                f"<polyline points='{xy}' fill='none' stroke='currentColor' stroke-width='1.6' stroke-linejoin='round' stroke-linecap='round'/></svg>")

    _RUNNING = ("queued", "crawling", "checking", "scoring")

    def _kind(a):
        if a["status"] in ("needs_capture", "failed") or _stalled(a):
            return "need"
        if a["status"] in _RUNNING:
            return "run"
        return "ok"

    # Attention first: blocked, failed and stalled, then running, then the
    # lowest scores. Newest first inside each.
    def _rank(g):
        a = g["latest"]
        k = _kind(a)
        s = a["overall_score"]
        return ({"need": 0, "run": 1}.get(k, 2),
                s if (k == "ok" and s is not None) else 999,
                -(a.get("created_at") or 0))
    groups = sorted(groups, key=_rank)

    _I = lambda d: (f"<svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' "
                    f"stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' "
                    f"aria-hidden='true'>{d}</svg>")
    IC_RUN = _I("<path d='M20 11a8 8 0 1 0-2.3 5.7'/><path d='M20 4v7h-7'/>")
    IC_PDF = _I("<path d='M14 3H6v18h12V7z'/><path d='M14 3v4h4M9 13h6M9 17h6'/>")
    IC_SNAP = _I("<path d='M4 5h16v14H4z'/><path d='M4 10h16M10 10v9'/>")
    IC_DEL = _I("<path d='M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13'/>")
    IC_DOTS = ("<svg class='ico' viewBox='0 0 24 24' fill='currentColor' aria-hidden='true'>"
               "<circle cx='5' cy='12' r='1.8'/><circle cx='12' cy='12' r='1.8'/>"
               "<circle cx='19' cy='12' r='1.8'/></svg>")
    IC_CHEV = _I("<path d='M6 9l6 6 6-6'/>")
    IC_FIX = _I("<path d='M14.7 6.3a4 4 0 0 0-5.4 5.4L4 17v3h3l5.3-5.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.5-2.5z'/>")

    cards = []
    for g in groups:
        a = g["latest"]
        dead = _stalled(a)
        kind = _kind(a)
        score = a["overall_score"]
        band = _band(score)
        spin = "<span class='spin'></span>" if (a["status"] in _RUNNING[1:] and not dead) else ""

        # Change since the run before, when both are scored.
        delta = ""
        prev = next((h["overall_score"] for h in g["history"]
                     if h.get("overall_score") is not None), None)
        if score is not None and prev is not None and score != prev:
            d = score - prev
            delta = (f"<span class='delta {'up' if d > 0 else 'dn'}' "
                     f"data-tip='Was {prev}'>{'+' if d > 0 else ''}{d}</span>")

        # Earlier runs load when opened: they were most of the page's bytes.
        hist = ""
        if g["history"]:
            n = len(g["history"])
            hist = (
                f"<details class='hist' data-key='{e(g['key'])}' ontoggle='histLoad(this)'>"
                f"<summary>{_MI['hist']}{n} earlier run{'s' if n != 1 else ''}</summary>"
                f"<div class='hload'>Loading…</div></details>")

        # The middle column: whatever most needs saying about this client.
        if a["status"] == "needs_capture":
            mid = (f"<div class='blk'>{_MI['shield']}<span>This site blocks our scanner</span>"
                   f"<a class='btn sm' href='/audits/{a['id']}'>Finish in my browser</a></div>")
        elif kind == "run":
            opts = a.get("options") or {}
            for _ in range(2):
                if isinstance(opts, str):
                    try:
                        opts = _json.loads(opts)
                    except Exception:  # noqa: BLE001
                        opts = {}
            tgt = int(opts.get("max_pages") or 0) if isinstance(opts, dict) else 0
            pct, why = _progress_pct(a["status"], a.get("progress") or "",
                                     a.get("pages_crawled") or 0, tgt, _conly_run(a))
            mid = (f"<div class='live'><div class='lbar{' indet' if pct is None else ''}'>"
                   f"<i style='width:{pct or 30}%'></i></div>"
                   f"<span>{spin}{e(why or a['status'].replace('_', ' '))}</span></div>")
        elif kind != "ok":
            label = ("stalled" if dead else e(a["status"].replace("_", " ")))
            mid = (f"<span class='chip {'stop' if dead else STATUS_PILL.get(a['status'], '')}'>"
                   f"{spin}{label}</span>")
        else:
            fix, errs, warns = _insights(a)
            counts = ((f"<span class='cnt cerr' data-tip='Errors'>{errs}</span>" if errs else "")
                      + (f"<span class='cnt cwarn' data-tip='Warnings'>{warns}</span>" if warns else ""))
            mid = (f"<div class='mtop'>{_cats(a)}{counts}</div>"
                   + (f"<div class='cfix' data-tip='Top fix'>{IC_FIX}<span>{e(fix)}</span></div>" if fix else ""))

        ringtip = " · ".join(x for x in (
            f"{a['coverage']} checks passed" if a.get("coverage") else "",
            f"{a['pages_crawled']} pages" if a.get("pages_crawled") else "") if x)
        q = f"{g['client']} {_host(a['target_url'])}".lower()
        prefill_attr = _h.escape(_json.dumps(_settings(a)), quote=True)
        cards.append(
            f"<div class='crow' data-k='{kind}' data-q=\"{e(q)}\">"
            f"<div class='cscore' data-band='{band}'"
            + (f" data-tip='{e(ringtip)}'" if ringtip else "")
            + f">{_ring(score, 44, 4)}</div>"
            f"<div class='cmain'>"
            f"<div class='ctop'><a class='cname' href='/audits/{a['id']}'>{e(g['client'])}</a>"
            + (f"<span class='rate' data-band='{band}'>{e(a['overall_rating'])}</span>"
               if a.get('overall_rating') and score is not None else "")
            + delta + _spark(g)
            + f"</div>"
            f"<a class='curl' href='{e(a['target_url'])}' target='_blank' rel='noopener'>{e(_host(a['target_url']))}</a>"
            f"</div>"
            f"<div class='cmid'>{mid}</div>"
            f"<span class='cwhen' data-tip='{_fmt_when(a.get('created_at'))}'>{_fmt_day(a.get('created_at'))}</span>"
            f"<div class='cact'>"
            # Run again fills the form; it never launches anything.
            f"<a class='btn' href='/audits/{a['id']}'>Open</a>"
            f"<details class='dots'><summary class='icb' data-tip='More' aria-label='More'>{IC_DOTS}</summary>"
            f"<div class='dmenu'>"
            f"<button type='button' class='ghost' data-prefill=\"{prefill_attr}\" onclick='prefill(this)'>{IC_RUN}Run again</button>"
            f"<a href='/audits/{a['id']}/view/pdf'>{IC_PDF}Client PDF</a>"
            f"<a href='/audits/{a['id']}/view/snapshot'>{IC_SNAP}3-page snapshot</a>"
            f"<form method='post' action='/audits/{a['id']}/delete' onsubmit=\"return confirm('Delete the newest run for {e(g['client'].replace(chr(39), ''))}?')\">"
            f"<button type='submit' class='ghost dz'>{IC_DEL}Delete</button></form>"
            f"</div></details>"
            f"<button type='button' class='ghost icb cx' data-tip='Details' aria-label='Details' onclick=\"this.closest('.crow').classList.toggle('open')\">{IC_CHEV}</button>"
            f"</div>"
            f"<div class='cfoot'>{_settings_panel(a)}{hist}</div>"
            f"</div>")

    listing = ("".join(cards) if cards else
               "<div class='empty'>Nothing scanned yet. Pick a site, any site.</div>")
    listing = (
        "<div class='card clist'>"
        "<div class='lhead'><div class='lsearch'>"
        "<svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' aria-hidden='true'><circle cx='10.5' cy='10.5' r='6.5'/><path d='M15.2 15.2 20.5 20.5'/></svg>"
        "<input id='lq' autocomplete='off' placeholder='Search clients' oninput='lFilter()'></div></div>"
        f"<div id='crows'>{listing}</div>"
        "<div class='empty' id='lnone' hidden>No clients match</div></div>")

    running = any(a["status"] in ("queued", "crawling", "checking", "scoring")
                  for a in audits)

    # ---- fleet strip -----------------------------------------------------
    # Averaged over SCORED audits only. Counting an unscored audit as zero
    # would drag the average down for the crime of not having finished yet.
    scored = [a["overall_score"] for a in audits if a["overall_score"] is not None]
    _running = [a for a in audits if a["status"] in
                ("queued", "crawling", "checking", "scoring")]
    n_run = sum(1 for a in _running if not _stalled(a))
    # COUNTED, NOT HIDDEN. Dropping stalled runs out of "in flight" and
    # nowhere else would trade a number that overstates for a number that
    # conceals — and the whole reason this tile matters is that someone is
    # looking at it to decide whether anything needs their attention.
    n_stalled = sum(1 for a in _running if _stalled(a))
    n_blocked = sum(1 for a in audits if a["status"] == "needs_capture")
    n_failed = sum(1 for a in audits if a["status"] == "failed")
    # kiri 12/31: the Creative Library's status cards - five, with a faint
    # icon in the corner. Problems are grouped into one card; the hover
    # names what is in it.
    def _tier(n, label, color, icon, tip, f=None):
        attr = (f" role='button' tabindex='0' data-f='{f}' onclick='tFilter(this)'"
                + (" aria-pressed='true'" if f == "all" else "")) if f else ""
        return (f"<div class='tier{' on' if f == 'all' else ''}{' tf' if f else ''}' style='--tc:{color}' data-tip='{e(tip)}'{attr}>"
                f"<span>{e(label)}</span><b>{e(n)}</b>"
                f"<svg viewBox='0 0 24 24' fill='none' aria-hidden='true'>{icon}</svg></div>")
    _need = n_stalled + n_blocked + n_failed
    _needtip = ", ".join(x for x in (
        f"{n_failed} failed" if n_failed else "",
        f"{n_blocked} blocked by the site" if n_blocked else "",
        f"{n_stalled} stalled" if n_stalled else "") if x) or "Nothing failed, blocked or stalled"
    _avg = round(sum(scored) / len(scored)) if scored else "-"
    stats = "<div class='tiers'>" + "".join([
        _tier(len(groups), "Clients", "#002D58",
              "<circle cx='9' cy='8' r='3.5'/><path d='M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M21.5 20a6.5 6.5 0 0 0-4-6'/>",
              f"{len(audits)} scans in all", "all"),
        _tier(_need, "Needs a look", "#A6192E" if _need else "#5B6678",
              "<path d='M12 3l9.5 17h-19z'/><path d='M12 10v4M12 17.2v.1'/>",
              _needtip, "need"),
        _tier(n_run + queue_depth, "Running", "#0066B3",
              "<circle cx='12' cy='12' r='9'/><path d='M10 8.5l5.5 3.5-5.5 3.5z'/>",
              f"{n_run} scanning, {queue_depth} waiting", "run"),
        _tier(_avg, "Avg score", "#F1B434",
              "<path d='M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z'/>",
              "Average of finished scans"),
    ]) + "</div>"

    # CAN THE WORKER ACTUALLY RUN THIS?
    #
    # Every AI platform key lives on the worker; this page is served by the API.
    # Offering a checkbox the worker has no keys for is how you find out by
    # running an audit and reading eight unanswered rows afterwards. The worker
    # publishes what it holds on startup, so the box can say up front which
    # assistants will answer — and disable itself when the answer is none.
    # One tick mark, reused in every phase pill. Inline SVG rather than a
    # character, for the same reason the report's lamp is drawn: a glyph is at
    # the mercy of whatever font actually loads.
    TICK = ("<svg viewBox='0 0 12 12' aria-hidden='true'>"
            "<path d='M2.5 6.4 4.7 8.6 9.5 3.6'/></svg>")
    caps = caps or {}
    plats = caps.get("ai_platforms") or []
    _NICE = {"chatgpt": "ChatGPT", "claude": "Claude", "gemini": "Gemini",
             "perplexity": "Perplexity", "ai_overview": "AI Overviews",
             "copilot": "Copilot"}
    if not caps.get("known"):
        AIVIS_ATTR = ""
        AIVIS_NOTE = "keys not reported yet"
    elif plats:
        # THE COUNT, NOT THE ROLL-CALL.
        #
        # "(AI Overviews, ChatGPT, Claude, Gemini, Perplexity - ~2 min - paid
        # per question)" is longer than every other pill in the row put
        # together, and the names are not a decision anyone makes here: which
        # assistants are reachable is decided by which keys the worker holds.
        # The number says the same thing in four characters, and the report
        # names them where naming them matters.
        AIVIS_ATTR = ""
        # THE TIME ESTIMATE HAD TO MOVE WITH THE SAMPLING.
        #
        # Each question is now asked three times rather than once, because a
        # single pass gives an interval too wide for the rate to support any
        # reading a client takes from it. That is three times the calls and
        # three times the spend, and a note still promising "~2 min" would be
        # the form quietly lying about what the box costs.
        AIVIS_NOTE = (f"{len(plats)} assistant"
                      f"{'s' if len(plats) != 1 else ''} &middot; asked 3&times; "
                      f"each &middot; ~5 min")
    else:
        # Disabled rather than merely discouraged. A ticked box that cannot do
        # anything is worse than one that explains why it is greyed out.
        AIVIS_ATTR = "disabled"
        AIVIS_NOTE = ("no AI platform keys set &mdash; add "
                      "OPENAI_API_KEY, ANTHROPIC_API_KEY, PERPLEXITY_API_KEY "
                      "or GEMINI_API_KEY there")

    # The state list and the industry vocabulary come from the scanner itself,
    # so the form cannot drift from what the checks actually support.
    try:
        from engine.consent.state_checks import STATE_CHECKS as _SC
        from engine.consent.industries import INDUSTRIES as _IND
    except Exception:  # noqa: BLE001
        _SC, _IND = {}, []
    NSTATES = len(_SC) or 20
    # The reputation scan spends DataForSEO credit per run, and it is the same
    # key the backlink and ranking collectors already use - so the note says
    # what it costs rather than whether it is available.
    REP_NOTE = "reviews, brand searches, page one for \u201creviews\u201d"
    # The state vocabulary goes to the browser so a market can be validated as
    # it is typed, with no round trip. Two facts per code: the full name, and
    # whether we have a law to check there. The second is the one that makes
    # the answer honest — a market in Georgia is perfectly valid and there is
    # nothing for the consent scan to test, which is a real finding rather
    # than a silent omission.
    try:
        from engine.geo import STATES as _GEO_STATES
    except Exception:  # noqa: BLE001
        _GEO_STATES = {}
    STATES_JSON = _json.dumps({c: [n, c in (_SC or {})]
                               for c, n in sorted(_GEO_STATES.items())})
    # THE SAME TABLE THE SCANNER USES, NOT A SECOND COPY OF IT.
    #
    # The pills are validated in the browser and the laws are decided in
    # Python. Two hand-maintained copies of a ZIP-to-state table would agree
    # right up until one of them was edited, and the failure would be a
    # market that looks fine on the form and gets no state checks - which is
    # silent, and legal. Generated from engine/geo.ZIP3_RANGES.
    try:
        from engine.geo import ZIP3_RANGES as _Z3
    except Exception:  # noqa: BLE001
        _Z3 = ()
    ZIP3_JSON = _json.dumps([[lo, hi, c] for lo, hi, c in _Z3])
    INDOPTS = "".join(f"<option value=\"{e(i)}\">" for i in _IND[:400])
    # ALL TWENTY, AS TOGGLES.
    #
    # The states box was free text, which is the wrong control for a closed
    # set of twenty: it cannot show what the options ARE, so a state we check
    # was invisible unless you already knew to type it. The standalone
    # scanner has always shown them as a toggle row and that is the right
    # answer — every state we can test, visible, with the ones the markets
    # imply already on.
    STATE_TOGGLES = "".join(
        f"<button type='button' class='tg' data-st='{c}' "
        f"onclick='stToggle(this)'>{c}</button>"
        for c in sorted(_SC or {}))
    try:
        from engine.consent.signatures import PRODUCT_PIXELS as _PP
    except Exception:  # noqa: BLE001
        _PP = {}
    PRODUCT_TOGGLES = "".join(
        f"<button type='button' class='tg' data-pr=\"{e(k)}\" "
        f"onclick='prToggle(this)'>{e(k)}</button>" for k in _PP)

    # The build moved to the top bar, where it is on EVERY page rather than
    # only this one. A second copy here is the same fact twice, above the
    # first number anyone came to read.
    body = f"""
    <div class='hero2'>
    <div class='hsub'>SEO, AI search and consent checks</div>
    {stats}

    <div class='card scanform' id='scanform'>
    <div class='opick' id='opick'><svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><circle cx='10.5' cy='10.5' r='6.5'/><path d='M15.2 15.2 20.5 20.5'/></svg><input id='oq' autocomplete='off' placeholder='Scan a client or site'>
      <span class='ofill' id='ofill'></span>
      <button type='button' class='ghost icb' id='scantg' data-tip='All settings' aria-label='All settings' onclick='scanOpen(true)'><svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' aria-hidden='true'><path d='M4 7h10M18 7h2M4 17h2M10 17h10'/><circle cx='16' cy='7' r='2'/><circle cx='8' cy='17' r='2'/></svg></button>
      <div class='olist' id='olist'></div></div>
    <div class='scanrest'>
    <form method='post' action='/audits' id='auditform'>
      <input type='hidden' name='phases' value='1'>

      <!-- WHO AND WHERE ---------------------------------------------------
           Reordered to the order a person actually knows things in: who the
           client is, then their site, then the facts about their business,
           then the accounts, then what to run. The old order opened with a
           URL and asked for the vertical before the name. -->
      <div class='fgrid'>
        <div><label>Client name</label>
          <input name='client_name' id='cname' placeholder='Grand Furniture'
                 onblur='accessAuto()' required></div>
        <div><label>Client website</label>
          <input name='target_url' id='turl' onchange='accessAuto()'
                 onblur='accessAuto()'
                 placeholder='https://www.example.com/' required></div>
      </div>
    </form>

    <!-- WHAT TO RUN -------------------------------------------------------
         TWO JOBS, NOT SEVEN CHECKBOXES.
         The old strip mixed a phase of the audit with a whole separate
         product and made them look like peers. They are not: one crawls the
         site and scores 322 checkpoints, the other loads pages in a browser
         and watches what fires. Either, or both. Each opens its own settings
         instead of scattering them across the form. -->
    <div class='runbar'>
      <div class='jobs'>
        <label class='job' id='jobaudit' data-tip='Full audit - crawls the site and scores 322 checkpoints'>
          <input type='checkbox' id='do_audit' name='do_audit' value='1'
                 checked form='auditform' onchange='jobSync()'>
          <span class='tick'>{TICK}</span><svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><circle cx='10.5' cy='10.5' r='6.5'/><path d='M15.2 15.2 20.5 20.5'/></svg>
          <b>Full audit</b>
        </label>
        <label class='job' id='jobconsent' data-tip='Consent check - cookie banner, pre-consent tags, state law'>
          <input type='checkbox' id='do_consent' name='run_consent' value='1'
                 checked form='auditform' onchange='jobSync()'>
          <span class='tick'>{TICK}</span><svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M12 3a9 9 0 1 0 9 9 4 4 0 0 1-4-4 4 4 0 0 1-4-4 1 1 0 0 0-1-1z'/><circle cx='8.5' cy='12.5' r='1'/><circle cx='12' cy='17' r='1'/><circle cx='15.5' cy='13' r='.8'/></svg>
          <b>Consent check</b>
        </label>
      </div>

      <div class='joblet' id='auditopts'>
        <div class='ph-wrap'>
          <label class='ph ph--ic' data-tip='Read and judge the pages - E-E-A-T, on-page, AI-readiness'><input type='checkbox' name='run_judgment'
            value='1' checked form='auditform'><span class='tick'>{TICK}</span><svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z'/><circle cx='12' cy='12' r='3'/></svg></label>
          <label class='ph ph--ic' data-tip='Search Console, Analytics, off-page'><input type='checkbox' name='run_collectors'
            value='1' checked form='auditform'><span class='tick'>{TICK}</span><svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M4 20V10M10 20V4M16 20v-7M22 20H2'/></svg></label>
          <label class='ph ph--ic' data-tip='Evidence screenshots - about 30s'><input type='checkbox' name='run_screenshots'
            value='1' checked form='auditform'><span class='tick'>{TICK}</span><svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M4 8h3l2-3h6l2 3h3v11H4z'/><circle cx='12' cy='13' r='3.5'/></svg></label>
          <label class='ph ph--ic' data-tip='Ask the AI assistants - {AIVIS_NOTE}'><input type='checkbox' name='run_aivis' value='1'
            {AIVIS_ATTR} form='auditform'><span class='tick'>{TICK}</span><svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z'/><path d='M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z'/></svg><span class='sr'>Ask the AI assistants - {AIVIS_NOTE}</span></label>
          <label class='ph ph--ic' data-tip='Reputation profile - {REP_NOTE}'><input type='checkbox' name='run_reputation'
            value='1' form='auditform'><span class='tick'>{TICK}</span><svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z'/></svg></label>
          <label class='ph ph--ic' data-tip='Reuse the last crawl'><input type='checkbox' name='reuse_crawl' value='1'
            checked form='auditform'><span class='tick'>{TICK}</span><svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M20 11a8 8 0 0 0-14.3-4.9L4 8M4 4v4h4M4 13a8 8 0 0 0 14.3 4.9L20 16M20 20v-4h-4'/></svg></label>
        </div>

      </div>

      <div class='gorow'>
        <button type='submit' form='auditform' id='gobtn'>Scan site</button>
        <span class='sm' id='gonote'></span>
      </div>
    </div>
      <details class='more' id='more'><summary><span>More details</span><span id='moresum' class='moresum'></span></summary>
      <div class='fgrid' style='margin-top:6px'>
        <div>
          <label>Industry<i class='tip' tabindex='0' data-tip="Also drives the health, children&#39;s and financial rules — FTC pixel enforcement, COPPA, GLBA.">i</i></label>
          <!-- One control, not a filter beside a select. A datalist IS the
               filter: type to narrow, or open it and scroll. Two boxes doing
               one job was the thing that needed removing.

               MORE THAN ONE, because businesses are more than one thing. A
               furniture retailer that also does financing is under the
               furniture rules AND the GLBA ones, and a single-value field
               made somebody choose which half of the law to check. The
               server has always accepted a comma-separated list here and
               derive_contexts() has always taken a list; only the form was
               narrower than the thing behind it. -->
          <div class='geobox' id='indbox'>
            <span id='indpills'></span>
            <input id='indinput' class='geoin' list='indlist'
                   autocomplete='off'
                   placeholder='Type to search 346 industries…'>
          </div>
          <datalist id='indlist'>{INDOPTS}</datalist>
          <input type='hidden' name='consent_industries' id='consent_industries'
                 form='auditform'>

        </div>
        <div><label>Partner name</label>
          <input name='partner' form='auditform' placeholder='Vici Media'></div>
      </div>

      <div style='margin-top:14px'>
        <label>Geographic targeting areas<i class='tip' tabindex='0' data-tip="Where the campaign runs. Cities, counties, states or ZIP codes - the state is what decides which privacy laws get checked, and a ZIP names its own.">i</i></label>
        <div class='geobox' id='geobox'>
          <span id='geopills'></span>
          <input id='geoinput' class='geoin' autocomplete='off'
                 placeholder='Knox County, TN — then Enter'>
        </div>
        <input type='hidden' name='primary_markets' id='primary_markets'
               form='auditform'>
        <div class='sm hint' id='geonote'></div>
      </div>

      <div style='margin-top:14px'>
        <label>Products they bought<i class='tip' tabindex='0' data-tip="Which pixels we expect to find. Without this the scan reports what IS firing; with it, it can report a product they pay for whose pixel never fires.">i</i></label>
        <div class='pickbox' id='prpick'><div class='pksum'><span class='pkchips'></span><button type='button' class='pkedit' onclick="this.closest('.pickbox').classList.toggle('open')" data-tip='Change' aria-label='Change'><svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M4 20h4L19 9l-4-4L4 16z'/><path d='M13.5 6.5l4 4'/></svg></button></div><div class='tgrow' id='prrow'>{PRODUCT_TOGGLES}</div></div>
        <input type='hidden' name='consent_products' id='consent_products'
               form='auditform'>
      </div>

      <div style='margin-top:14px'>
        <label>Conversion URLs<i class='tip' tabindex='0' data-tip="Scanned as well as the homepage. A thank-you page is where conversion pixels actually fire, so it is the page most likely to carry an ungated one. Paste a list — the URLs are picked out of it.">i</i></label>
        <div class='geobox' id='cvbox'>
          <span id='cvpills'></span>
          <input id='cvinput' class='geoin' autocomplete='off'
                 placeholder='clientsite.com/thank-you'>
        </div>
        <input type='hidden' name='conversion_urls' id='conversion_urls'
               form='auditform'>
      </div>
    <!-- GOOGLE ACCESS ----------------------------------------------------->
    <div style='margin-top:18px;padding-top:16px;border-top:1px solid var(--line-2)'>
      <button type='button' class='btn ghost' id='ckbtn'
              onclick='checkAccess()'>Check Google access</button>
      <div id='ckout' class='sm'
           style='color:var(--muted);margin-top:8px;line-height:1.6'></div>
    </div>
    <!-- EVEN THIRDS ACROSS THE FULL WIDTH.
         auto-fit with a 255px minimum packed the three pickers into the left
         half of a wide screen, so each note wrapped to eleven lines in a
         narrow column while the right half sat empty. The notes are the
         longest thing here; giving them the width they need is what makes
         them short. -->
    <div id='pickers' style='display:none;margin-top:10px;
         grid-template-columns:repeat(3,minmax(0,1fr));gap:18px'>
      <div><label>Search Console property<i class='tip' tabindex='0' data-tip='Client adds digital@reporting.zone'>i</i><span id='gscmark'></span></label>
        <div class='combo'><input class='pfilter' id='gscq' placeholder='Search properties' autocomplete='off'><div class='olist' id='gsclist'></div></div>
        <select name='gsc_property' id='gscsel' form='auditform'></select>
        <div class='anote' id='gscnote'></div></div>
      <div><label>GA4 property<i class='tip' tabindex='0' data-tip='Client adds digital@reporting.zone'>i</i><span id='ga4mark'></span></label>
        <div class='combo'><input class='pfilter' id='ga4q' placeholder='Search properties' autocomplete='off'><div class='olist' id='ga4list'></div></div>
        <select name='ga4_property_id' id='ga4sel' form='auditform'></select>
        <div class='anote' id='ga4note'></div></div>
      <div><label>Tag Manager container<i class='tip' tabindex='0' data-tip='Ours if it&#39;s on the Account Map. If not, client adds tagops1@reporting.zone'>i</i><span id='gtmmark'></span></label>
        <div class='combo'><input class='pfilter' id='gtmq' placeholder='Search containers' autocomplete='off'><div class='olist' id='gtmlist'></div></div>
        <select name='gtm_container' id='gtmsel' form='auditform'></select>
        <div class='anote' id='gtmnote'></div></div>
      <!-- WHICH LOGIN, BY NAME.
           A picker with nothing in it is a request to the client, and the
           request needs an address. Two different ones, which is exactly why
           nobody should be recalling them from memory at the moment they are
           writing the email. Stated once, under the three fields it applies
           to, so it is on screen before the check has even been run. -->
    </div>

        <!-- CRAWL SETTINGS ARE NOT PHASES.
             The two override toggles sat in the same pill row as "Read and
             judge the pages" and "Ask the AI assistants", which are decisions
             about what this audit COVERS. These two are decisions about how
             the crawler talks to one server, they are both on auto, and most
             runs should never touch them - so they sit down here with Max
             pages, smaller and quieter, as settings rather than choices. -->
        <div class='crawlrow' id='crawlrow'>
          <div style='max-width:170px'>
            <label>Max pages</label>
            <input name='max_pages' type='number' value='150' min='1' max='500'
                   form='auditform'>
          </div>
          <div>
            <label>Crawl overrides</label>
            <div class='ph-wrap' style='margin-top:6px'>
              <label class='ph ph--set'><input type='checkbox' name='browser_ua'
                value='1' form='auditform'><span class='tick'>{TICK}</span>
                Browser user-agent
                <span class='note'>auto</span></label>
              <label class='ph ph--set'><input type='checkbox' name='render_js'
                value='1' form='auditform'><span class='tick'>{TICK}</span>
                Render JavaScript
                <span class='note'>auto</span></label>
            </div>
          </div>
        </div>

      <div class='joblet' id='consentopts'>
        <div class='fgrid'>
          <div>
            <label>States to check
              <span class='note' id='cstatesrc'></span></label>
            <div class='pickbox' id='stpick'><div class='pksum'><span class='pkchips'></span><button type='button' class='pkedit' onclick="this.closest('.pickbox').classList.toggle('open')" data-tip='Change' aria-label='Change'><svg class='ico' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'><path d='M4 20h4L19 9l-4-4L4 16z'/><path d='M13.5 6.5l4 4'/></svg></button></div><div class='tgrow' id='strow'>{STATE_TOGGLES}</div></div>
            <input type='hidden' name='consent_states' id='cstates'
                   form='auditform'>
            <div class='sm hint' id='cstatenote'></div>
          </div>
          <div>
            <label>Implementation<i class='tip' tabindex='0' data-tip="Who owns the tags. A pixel firing pre-consent in a container we own is our work queue; the same pixel in the client&#39;s container is a conversation.">i</i></label>
            <select name='implementation' form='auditform'>
              <option value=''>Not specified</option>
              <option value='vici_gtm'>Vici-owned GTM</option>
              <option value='client_gtm'>Client-owned GTM</option>
              <option value='client_placement'>Client placement</option>
              <option value='hardcoded'>Hardcoded in the site</option>
            </select>

          </div>
        </div>
      </div>

      </details>
    </div></div>
    </div>

    {listing}

    <script>{_DASH_JS}
    // Preflight, not a gate. It never blocks submission — a probe that is
    // wrong about GA4 (it scans by name only, for speed) must not stop a real
    // audit from running.
    // THE ACCESS CHECK RUNS ITSELF AGAIN.
    //
    // It used to fire as soon as there was a URL to check, and somewhere in
    // the move to per-dropdown pills that call was lost - so the pickers
    // stayed empty until somebody thought to press a button, which is exactly
    // the state the button exists to rescue you FROM.
    //
    // Fires on the URL field losing focus or changing, once per URL, and only
    // when the URL is plausible. The button stays for a retry after fixing a
    // login on Google's side, where nothing about this form has changed.
    var _ckFor = '';
    function accessAuto() {{
      var el = document.getElementById('turl');
      var u = (el && el.value || '').trim();
      var cn = (document.getElementById('cname') || {{value: ''}}).value.trim();
      // KEYED ON BOTH, because the name is now part of the question. Typing
      // the URL first and the client name second used to leave the check
      // answered from the URL alone and never re-asked.
      var k = u + '|' + cn;
      if (!u || !/\.[a-z]{{2,}}/i.test(u) || k === _ckFor) return;
      _ckFor = k;
      checkAccess();
    }}

    async function checkAccess() {{
      var u = document.getElementById('turl').value.trim();
      var out = document.getElementById('ckout');
      var btn = document.getElementById('ckbtn');
      if (!u) {{ out.textContent = 'Enter a URL first.'; return; }}
      if (!/^https?:\\/\\//.test(u)) {{ u = 'https://' + u; }}
      btn.disabled = true; out.style.color = 'var(--muted)';
      out.textContent = 'Checking…';
      try {{
        // The client name travels with the check — a property named after
        // the client rather than the URL is the common case, not the edge.
        var cn = (document.getElementById('cname')
                  || {{value: ''}}).value.trim();
        var r = await fetch('/api/access-check?target_url='
                            + encodeURIComponent(u)
                            + (cn ? '&client_name=' + encodeURIComponent(cn) : ''));
        var d = await r.json();
        if (!r.ok) {{ throw new Error(d.detail || r.status); }}
        // THE STATUS IS WORN BY THE FIELD IT DESCRIBES.
        //
        // This used to render three pills in a block of their own, directly
        // above three dropdowns that already named the same three properties.
        // "https://ootenlawfirm.com/ \u00b7 via reporting-zone" appeared twice
        // on one screen, six inches apart, and the reader had to work out that
        // the two halves were the same fact.
        //
        // So the mark and one word go on the label, and the sentence that
        // explains a miss goes under the select that can fix it. When the
        // answer is simply yes, the dropdown below IS the answer and nothing
        // else is printed.
        function badge(which, st) {{
          // FOUR states, not three. `ours` marks a gap on OUR side \u2014 an
          // env var we have not set, or a scope our logins have not approved.
          // It renders amber rather than red on purpose: a red cross next to
          // "Tag Manager" reads as the client withholding access, and sends
          // someone to write an email about a problem that is two minutes of
          // our own re-consent.
          st = st || {{ok: false}};
          var cls  = st.ok ? 'amark--ok'
                   : (st.ours || st.partial) ? 'amark--hold' : 'amark--no';
          var sym  = st.ok ? '\u2713'
                   : (st.ours || st.partial) ? '!' : '\u2717';
          var word = st.map ? 'ours' : st.ok ? 'found'
                   : st.ours ? 'ours to fix'
                   : st.partial ? 'no quick match' : 'not found';
          var m = document.getElementById(which + 'mark');
          if (m) {{
            m.className = 'amark ' + cls;
            m.innerHTML = '<b>' + sym + '</b>' + word;
          }}
          // The note carries only what the dropdown cannot. On a match the
          // selected option already reads "property \u00b7 login", so saying it
          // again here would be the same duplication one level down.
          var n = document.getElementById(which + 'note');
          if (n) {{
            n.textContent = st.ok ? '' : (st.detail || (st.partial
              ? 'No quick match \u2014 the audit looks wider than this URL. '
                + 'Pick the right one below.'
              : 'Pick it below if it is listed, or ask the client for access.'));
          }}
        }}
        out.style.color = '';
        out.innerHTML = '';
        badge('gsc', d.gsc); badge('ga4', d.ga4); badge('gtm', d.gtm);
        loadProperties(d);
      }} catch (e) {{
        out.style.color = 'var(--serious)';
        out.textContent = 'Check failed: ' + e.message;
      }} finally {{ btn.disabled = false; }}
    }}

    // Every property we can see, so a miss is checkable rather than final.
    // The matcher is right most of the time and wrong in ways it cannot know
    // about — a property named nothing like its domain, a client on a
    // subdomain, a GSC entry that is a domain property. When it misses, the
    // question is "what IS in there", and the answer is one click away.
    var ALL = null;
    async function loadProperties(probe) {{
      var box = document.getElementById('pickers');
      box.style.display = 'grid';
      if (!ALL) {{
        try {{ ALL = await (await fetch('/api/properties')).json(); }}
        catch (e) {{ ALL = {{gsc: [], ga4: []}}; }}
      }}
      fill('gsc', ALL.gsc.map(function (r) {{
        return {{v: r.site, t: r.site + '  ·  ' + r.login}};
      }}), probe.gsc.ok ? probe.gsc.property : null);
      fill('ga4', ALL.ga4.map(function (r) {{
        return {{v: r.id, t: r.name + '  ·  ' + r.id + '  ·  ' + r.login}};
      }}), probe.ga4.ok ? probe.ga4.property : null);
      // The container the PAGE loads is preselected when we hold it, because
      // that is the only container that can be the right answer — an operator
      // picking by name from an agency's several hundred is picking blind.
      var gtmRows = (ALL.gtm || []).map(function (r) {{
        return {{v: r.public_id,
                t: r.account + '  ·  ' + r.container + '  ·  ' + r.public_id}};
      }});
      // On the Account Map but not in this service's logins: still pickable.
      if (probe.gtm && probe.gtm.map && !gtmRows.some(function (r) {{ return r.v === probe.gtm.property; }}))
        gtmRows.unshift({{v: probe.gtm.property, t: probe.gtm.property + '  ·  ' + probe.gtm.name}});
      fill('gtm', gtmRows, (probe.gtm && probe.gtm.ok) ? probe.gtm.property : null);
      applyPending();
    }}

    // A HAND-PICKED PROPERTY THAT WAS NEVER RE-APPLIED.
    //
    // `_pendingProps` has been set by Run again for several builds and read by
    // nothing — so the operator's stored choice was carried all the way to the
    // form and then dropped on the floor, and the pickers came back on the
    // automatic match or on nothing. It looked exactly like the settings not
    // being saved, because in the only sense that matters they were not.
    //
    // The operator's choice beats the automatic match on purpose: they made it
    // BECAUSE the matcher was wrong, and a re-run that quietly reverts to the
    // wrong answer is worse than one that never offered.
    function applyPending() {{
      var p = window._pendingProps;
      if (!p) return;
      var hit = [];
      [['gsc', p.gsc], ['ga4', p.ga4], ['gtm', p.gtm]].forEach(function (x) {{
        if (!x[1]) return;
        var sel = document.getElementById(x[0] + 'sel');
        if (!sel) return;
        // Only if the value is actually in the list — a property that has
        // since been revoked must not become a silently-selected blank.
        var known = (sel._rows || []).some(function (r) {{ return r.v === x[1]; }});
        if (!known) return;
        sel._sel = x[1];
        paint(x[0]);
        sel.value = x[1];
        comboShow(x[0]);
        hit.push(x[0].toUpperCase());
        var m = document.getElementById(x[0] + 'mark');
        if (m) {{ m.className = 'amark amark--ok';
                 m.innerHTML = '<b>\\u2713</b>your pick'; }}
        var n = document.getElementById(x[0] + 'note');
        if (n) n.textContent = 'Kept from the last run for this client.';
      }});
      window._pendingProps = null;
      var gn = document.getElementById('gonote');
      if (gn && hit.length) {{
        gn.textContent = 'Settings loaded — ' + hit.join(', ')
          + ' kept from the last run. Change anything, then Scan site.';
      }}
    }}

    // A NATIVE SELECT OF FOUR HUNDRED IS NOT A PICKER.
    //
    // When the matcher misses, the operator has to find one property among
    // every property four Vici logins can see — and a <select> gives them
    // type-ahead on the FIRST character only. "Belmont" finds nothing if the
    // option starts with the account name. So each picker gets a filter that
    // matches anywhere in the row, and the count says how much is hidden,
    // because a list that silently shrank is worse than a long one.
    function paint(which) {{
      var sel = document.getElementById(which + 'sel');
      var q = '';  // the type-ahead above filters; the select holds the pick
      var rows = sel._rows || [];
      var keep = q ? rows.filter(function (r) {{
        return (r.t || '').toLowerCase().indexOf(q) >= 0;
      }}) : rows;
      var cur = sel.value;
      sel.innerHTML = '';
      var none = document.createElement('option');
      none.value = '';
      none.textContent = q
        ? (keep.length + ' of ' + rows.length + ' match “' + q + '”')
        : (sel._sel ? 'Matched automatically — leave as is'
                    : 'No match — pick one, or leave blank');
      sel.appendChild(none);
      keep.forEach(function (r) {{
        var o = document.createElement('option');
        o.value = r.v; o.textContent = r.t;
        sel.appendChild(o);
      }});
      // Keep the current choice even when the filter would hide it — a filter
      // that silently clears a selection is a filter that loses work.
      if (cur && !keep.some(function (r) {{ return r.v === cur; }})) {{
        var k = rows.filter(function (r) {{ return r.v === cur; }})[0];
        if (k) {{
          var o2 = document.createElement('option');
          o2.value = k.v; o2.textContent = k.t + '  (selected)';
          sel.appendChild(o2);
        }}
      }}
      sel.value = cur || '';
      // The select grows while filtering so the matches are visible at once
      // rather than one at a time behind a scroll.
      sel.size = q && keep.length > 1 ? Math.min(10, keep.length + 1) : 0;
    }}

    function fill(which, rows, selected) {{
      var sel = document.getElementById(which + 'sel');
      sel._rows = rows;
      sel._sel = selected || '';
      comboWire(which);
      paint(which);
      // A matched property is preselected but NOT forced: leaving the blank
      // option is the same as before this existed, and the audit re-matches.
      if (selected) {{ sel.value = selected; }}
      comboShow(which);
    }}

    // ONE BOX PER PROPERTY (kiri 1/2): type to search, pick from the list.
    // The hidden select underneath is still the form field.
    function comboLabel(which) {{
      var sel = document.getElementById(which + 'sel');
      var r = (sel._rows || []).filter(function (x) {{ return x.v === sel.value; }})[0];
      return r ? r.t : '';
    }}
    function comboShow(which) {{
      var q = document.getElementById(which + 'q');
      if (document.activeElement !== q) q.value = comboLabel(which);
    }}
    function comboList(which) {{
      var sel = document.getElementById(which + 'sel');
      var q = document.getElementById(which + 'q');
      var box = document.getElementById(which + 'list');
      var t = q.value.trim().toLowerCase();
      var rows = (sel._rows || []).filter(function (r) {{ return !t || (r.t || '').toLowerCase().indexOf(t) >= 0; }});
      box.innerHTML = "<a href='#' data-v=''><span>Leave blank</span></a>" + rows.slice(0, 60).map(function (r) {{
        return "<a href='#' data-v='" + oEsc(r.v) + "'" + (r.v === sel.value ? " class='on'" : "") + "><b>" + oEsc(r.t) + "</b></a>";
      }}).join('') + (rows.length ? '' : "<div class='onone'>No match</div>");
      box.classList.add('on');
    }}
    function comboWire(which) {{
      var q = document.getElementById(which + 'q');
      if (q._wired) return;
      q._wired = true;
      var box = document.getElementById(which + 'list');
      var sel = document.getElementById(which + 'sel');
      q.addEventListener('focus', function () {{ q.select(); comboList(which); }});
      q.addEventListener('input', function () {{ comboList(which); }});
      q.addEventListener('keydown', function (ev) {{
        if (ev.key === 'Escape') {{ box.classList.remove('on'); q.blur(); }}
        if (ev.key === 'Enter') {{
          ev.preventDefault();
          var a = box.querySelector('a[data-v]:not([data-v=""])');
          if (a) a.dispatchEvent(new MouseEvent('mousedown', {{bubbles: true}}));
        }}
      }});
      q.addEventListener('blur', function () {{ setTimeout(function () {{ box.classList.remove('on'); comboShow(which); }}, 120); }});
      box.addEventListener('mousedown', function (ev) {{
        var a = ev.target.closest('a[data-v]'); if (!a) return;
        ev.preventDefault();
        sel.value = a.dataset.v;
        sel.dispatchEvent(new Event('change', {{bubbles: true}}));
        box.classList.remove('on');
        q.value = comboLabel(which); q.blur();
      }});
    }}

    // Re-audit a client without retyping their intake. The button carries the
    // whole settings object, so nothing is read off an old report by eye.
    // ---- market pills, and the states they imply -------------------------
    //
    // Mirrors engine/geo.py deliberately. The server is still the authority —
    // it re-parses on submit — but a market that resolves to no state has to
    // be visible WHILE it is being typed, because that is the only moment
    // anyone can fix it. Finding out afterwards means finding out from a
    // report that quietly checked nothing.
    var GEO_STATES = {STATES_JSON};
    var ZIP3 = {ZIP3_JSON};
    var GEO_BYNAME = {{}};
    Object.keys(GEO_STATES).forEach(function (c) {{
      GEO_BYNAME[GEO_STATES[c][0].toLowerCase()] = c;
    }});
    GEO_BYNAME['washington dc'] = 'DC';
    GEO_BYNAME['district of columbia'] = 'DC';
    var MARKETS = [];
    var STATES_TOUCHED = false;

    function zipState(t) {{
      var m = String(t || '').trim().match(/^(\d{{5}})(?:-\d{{4}})?$/);
      if (!m) return null;
      var z = parseInt(m[1].slice(0, 3), 10);
      for (var i = 0; i < ZIP3.length; i++) {{
        if (z >= ZIP3[i][0] && z <= ZIP3[i][1]) return ZIP3[i][2];
      }}
      return null;
    }}

    // A NATIONAL TARGET IS EVERY STATE, NOT NO STATE.
    //
    // "US" and "united states" resolved to nothing, so a client selling
    // nationwide got a question-mark pill and an empty state list — the most
    // exposed client with the emptiest legal section. Mirrors is_national()
    // in engine/geo.py; the server re-parses on submit and is the authority.
    var GEO_NATIONAL = {{'us':1,'u.s.':1,'u.s.a.':1,'usa':1,'united states':1,
      'united states of america':1,'national':1,'nationwide':1,
      'nation-wide':1,'all 50 states':1,'50 states':1,'all states':1,
      'country-wide':1,'countrywide':1,'coast to coast':1}};

    function geoIsNational(label) {{
      var t = String(label || '').trim().replace(/[\s,\.]+$/, '').toLowerCase();
      return !!GEO_NATIONAL[t];
    }}

    function geoState(label) {{
      var t = (label || '').trim().replace(/,+$/, '');
      if (!t) return null;
      var z = zipState(t);
      if (z) return z;
      if (GEO_STATES[t.toUpperCase()]) return t.toUpperCase();
      if (GEO_BYNAME[t.toLowerCase()]) return GEO_BYNAME[t.toLowerCase()];
      var m = t.match(/[,\s]+([A-Za-z.\s]{{2,30}})$/);
      if (m) {{
        var tail = m[1].trim().replace(/\.+$/, '');
        if (GEO_STATES[tail.toUpperCase()]) return tail.toUpperCase();
        if (GEO_BYNAME[tail.toLowerCase()]) return GEO_BYNAME[tail.toLowerCase()];
      }}
      var parts = t.split(',');
      for (var i = 0; i < parts.length; i++) {{
        var p = parts[i].trim();
        if (GEO_STATES[p.toUpperCase()]) return p.toUpperCase();
        if (GEO_BYNAME[p.toLowerCase()]) return GEO_BYNAME[p.toLowerCase()];
      }}
      return null;
    }}

    function geoEsc(t) {{
      return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;')
                      .replace(/"/g, '&quot;');
    }}

    function geoRender() {{
      var box = document.getElementById('geopills');
      if (!box) return;
      box.innerHTML = MARKETS.map(function (label, i) {{
        // A NATIONAL MARKET IS NOT A STATE CODE.
        //
        // This read `st = 'US'` for a nationwide target and then looked it up
        // in GEO_STATES, which holds real states only — so the lookup threw,
        // and because every pill is built inside one .map() the exception
        // took the WHOLE box down. Not one broken pill: no pills at all, for
        // any market, with nothing in the console to say why.
        //
        // Two fixes, and the second matters more than the first. National is
        // its own branch rather than a fake state code; and every GEO_STATES
        // read below is guarded, so a code this table has never heard of can
        // cost its own pill a label and nothing else.
        var nat = geoIsNational(label);
        var st = nat ? null : geoState(label);
        var row = (st && GEO_STATES[st]) || null;
        var shown = label;
        // "Anderson County, TN" beside a TN tag says TN twice. Strip the
        // state off the label and let the tag carry it — the full string is
        // still what gets submitted and still what the tooltip shows.
        if (row) {{
          // A CHARACTER CLASS WITH NO BACKSLASH, deliberately. This string
          // passes through a Python f-string and then a JS string literal, and
          // '\s' survives neither intact — it arrived as the letter s, so the
          // class matched commas and esses and stripped nothing. A comma and
          // a space are all this needs, and they cannot be mangled.
          shown = label.replace(
            new RegExp('[, ]+(' + st + '|'
                       + row[0].replace(/ /g, '[ ]+') + ')$', 'i'),
            '').trim() || label;
        }}
        var tag = nat ? 'ALL' : (st || '?');
        var tip = nat
          ? label + ' — nationwide, so every state law we check applies'
          : (row ? label + ' — ' + row[0]
                 : 'No state found — this market cannot be matched to a '
                   + 'privacy law');
        return '<span class="gp' + (nat || st ? '' : ' bad') + '" title="'
             + geoEsc(tip) + '">'
             + '<b>' + geoEsc(shown) + '</b>'
             + '<span class="st">' + tag + '</span>'
             + '<button type="button" aria-label="Remove ' + geoEsc(label)
             + '" onclick="geoDrop(' + i + ')">&times;</button></span>';
      }}).join('');
      document.getElementById('primary_markets').value = MARKETS.join(' \u00d7 ');
      geoSyncStates();
    }}

    function geoDrop(i) {{ MARKETS.splice(i, 1); geoRender(); }}

    function geoAdd(raw) {{
      // One paste can carry a whole list, so split on the same separators the
      // server does rather than making someone re-enter thirteen counties.
      // The newline escape below is DOUBLED on purpose. This JS lives
      // Python f-string, so a single backslash-n is a real newline by the
      // time the page is written — which closed the regex literal
      // mid-expression and took the whole script down with
      // "Invalid regular expression: missing /".
      var parts = (raw || '').split(/[\u00d7\u2715\u2716;|\\n]|\s[xX]\s/);
      // A COMMA IS PART OF "Knox County, TN" AND A SEPARATOR IN "37314, 37354".
      //
      // Splitting on every comma turned one market into two pills - "Knox
      // County" with no state, and a stray "TN" - which is exactly what the
      // placeholder tells people to type. Not splitting at all leaves a
      // pasted list of eighty ZIPs as a single pill. The test that tells them
      // apart is whether EVERY piece stands on its own as a market: two ZIPs
      // do, a county and its state do not.
      var out = [];
      parts.forEach(function (p) {{
        var bits = p.split(',').map(function (x) {{ return x.trim(); }})
                    .filter(Boolean);
        if (bits.length > 1 && bits.every(function (b) {{
              return geoState(b) !== null;
            }})) {{
          out = out.concat(bits);
        }} else {{
          out.push(p);
        }}
      }});
      out.forEach(function (c) {{
        var label = c.replace(/\s+/g, ' ').trim().replace(/^,|,$/g, '').trim();
        if (!label) return;
        var dupe = MARKETS.some(function (m) {{
          return m.toLowerCase() === label.toLowerCase();
        }});
        if (!dupe) MARKETS.push(label);
      }});
      geoRender();
    }}

    function geoSyncStates() {{
      var codes = [], seen = {{}}, national = false;
      MARKETS.forEach(function (m) {{
        if (geoIsNational(m)) {{ national = true; return; }}
        var st = geoState(m);
        if (st && !seen[st]) {{ seen[st] = 1; codes.push(st); }}
      }});
      if (national) {{
        // Every state in the map, because a nationwide seller is subject to
        // all of them. The ones we have no checks for are still reported as
        // unchecked rather than quietly dropped.
        Object.keys(GEO_STATES).forEach(function (c) {{
          if (GEO_STATES[c][1] && !seen[c]) {{ seen[c] = 1; codes.push(c); }}
        }});
      }}
      codes.sort();
      var check = codes.filter(function (c) {{ return GEO_STATES[c][1]; }});
      var noLaw = codes.filter(function (c) {{ return !GEO_STATES[c][1]; }});
      var src = document.getElementById('cstatesrc');
      var note = document.getElementById('cstatenote');
      // Suggest, never overwrite. A state the operator turned on or off by
      // hand stays that way; the markets only pre-light the ones nobody has
      // expressed an opinion about.
      document.querySelectorAll('#strow .tg').forEach(function (b) {{
        if (b.dataset.pinned) return;
        b.classList.toggle('auto', check.indexOf(b.dataset.st) >= 0);
      }});
      stSync();
      // NO CAPTION ABOUT WHERE THE SELECTION CAME FROM.
      // "yours, edited by hand" narrated a thing the operator had just done,
      // in a voice nobody uses. The chips already show what is on.
      if (src) src.textContent = '';
      if (!note) return;
      // WAS: "All twenty states with a law we check. Filled means chosen;
      // outlined means your markets imply it." A legend for a control the
      // reader is already operating. What is left is the only part that
      // carries information they cannot see on the chips - a market of theirs
      // that has no law to test.
      var msg = '';
      if (noLaw.length) {{
        msg += '<span style="color:var(--muted)">' + noLaw.join(', ')
             + ' ' + (noLaw.length === 1 ? 'is' : 'are')
             + ' in your markets and ' + (noLaw.length === 1 ? 'has' : 'have')
             + ' no comprehensive law in our map \u2014 nothing to test there,'
             + ' which is a real answer rather than a gap.</span>';
      }}
      note.innerHTML = msg;
    }}

    // ---- state and product toggles ---------------------------------------
    function stSync() {{
      var on = [];
      document.querySelectorAll('#strow .tg').forEach(function (b) {{
        if (b.classList.contains('on') || b.classList.contains('auto')) {{
          on.push(b.dataset.st);
        }}
      }});
      var h = document.getElementById('cstates');
      if (h) h.value = on.join(' ');
    }}
    function stToggle(b) {{
      STATES_TOUCHED = true;
      b.dataset.pinned = '1';
      // A suggested state clicked once becomes a chosen one; clicked again it
      // is off and stays off even if the markets keep implying it.
      if (b.classList.contains('auto')) {{
        b.classList.remove('auto'); b.classList.add('on');
      }} else {{
        b.classList.toggle('on');
      }}
      stSync();
      var src = document.getElementById('cstatesrc');
      if (src) src.textContent = '';
    }}
    function prToggle(b) {{
      b.classList.toggle('on');
      var on = [];
      document.querySelectorAll('#prrow .tg.on').forEach(function (x) {{
        on.push(x.dataset.pr);
      }});
      var h = document.getElementById('consent_products');
      if (h) h.value = on.join(',');
    }}

    // ---- conversion URLs, same pill pattern as the markets ---------------
    // Industries, as pills. Same shape as the markets and conversion URLs
    // above: an array, a render, a hidden field that carries the canonical
    // comma-joined string the server already knows how to split.
    var INDS = [];
    function indRender() {{
      var box = document.getElementById('indpills');
      if (!box) return;
      box.innerHTML = INDS.map(function (v, i) {{
        return '<span class="gp" title="' + geoEsc(v) + '"><b>'
             + geoEsc(v) + '</b><button type="button" aria-label="Remove '
             + geoEsc(v) + '" onclick="indDrop(' + i + ')">&times;</button>'
             + '</span>';
      }}).join('');
      document.getElementById('consent_industries').value = INDS.join(', ');
    }}
    function indDrop(i) {{ INDS.splice(i, 1); indRender(); }}
    function indAdd(raw) {{
      String(raw || '').split(',').forEach(function (chunk) {{
        var v = chunk.trim();
        if (!v) return;
        var dupe = INDS.some(function (x) {{
          return x.toLowerCase() === v.toLowerCase();
        }});
        if (!dupe) INDS.push(v);
      }});
      indRender();
    }}

    var CONVS = [];
    function cvRender() {{
      var box = document.getElementById('cvpills');
      if (!box) return;
      box.innerHTML = CONVS.map(function (u, i) {{
        return '<span class="gp" title="' + geoEsc(u) + '"><b>'
             + geoEsc(u.replace(/^https?:\/\//, '').slice(0, 42))
             + '</b><button type="button" aria-label="Remove" onclick="cvDrop('
             + i + ')">&times;</button></span>';
      }}).join('');
      document.getElementById('conversion_urls').value = CONVS.join(' ');
    }}
    function cvDrop(i) {{ CONVS.splice(i, 1); cvRender(); }}

    // HARVEST URLS OUT OF WHATEVER GETS PASTED, and drop the rest.
    //
    // Lifted from the standalone scanner, which learned this the hard way:
    // people paste a line out of an email — "thank you page is
    // clientsite.com/thanks (and the quote form)" — and splitting on
    // whitespace turns every word into a pill. A real TLD is required, so
    // "e.g." and sentence fragments never qualify, and trailing punctuation
    // is stripped so a URL at the end of a sentence survives the full stop.
    function cvExtract(chunk) {{
      var out = [];
      var re = /(https?:\/\/[^\s,]+|(?:www\.)?[a-z0-9][a-z0-9-]*(?:\.[a-z]{{2,}})+(?:\/[^\s,]*)?)/gi;
      var m;
      while ((m = re.exec(chunk || ''))) {{
        var u = m[0].replace(/[)"'\]>,;.:]+$/, '');
        if (u.replace(/^https?:\/\//i, '').split('/')[0].indexOf('.') >= 0) {{
          out.push(u);
        }}
      }}
      return out;
    }}

    // Same normalization the scanner dedupes on: scheme, www and trailing
    // slashes are noise, so /contact and https://www.site.com/contact/ are
    // one URL rather than two pills that scan the same page twice.
    function cvNorm(u) {{
      return (u || '').trim().toLowerCase()
        .replace(/^https?:\/\//, '').replace(/^www\./, '')
        .replace(/\/+$/, '');
    }}

    function cvAdd(raw) {{
      var site = cvNorm((document.getElementById('turl') || {{}}).value || '');
      cvExtract(raw).forEach(function (u) {{
        var key = cvNorm(u);
        if (!key) return;
        // The homepage is already scanned. Adding it here would scan it twice
        // and double every pixel it finds.
        if (key === site) return;
        var dupe = CONVS.some(function (x) {{ return cvNorm(x) === key; }});
        if (!dupe) CONVS.push(u);
      }});
      cvRender();
    }}

    function geoInit() {{
      var input = document.getElementById('geoinput');
      if (!input) return;
      input.addEventListener('keydown', function (ev) {{
        // NOT ON A COMMA. "Knox County, TN" is one market and the comma is
        // inside it - committing on the keystroke split it in half before the
        // state had been typed.
        if (ev.key === 'Enter' || ev.key === 'Tab') {{
          if (!input.value.trim()) return;
          ev.preventDefault();
          geoAdd(input.value);
          input.value = '';
        }} else if (ev.key === 'Backspace' && !input.value && MARKETS.length) {{
          geoDrop(MARKETS.length - 1);
        }}
      }});
      // Typing a market and submitting without pressing Enter is the obvious
      // way to lose one, so commit whatever is in the box on blur too.
      input.addEventListener('blur', function () {{
        if (input.value.trim()) {{ geoAdd(input.value); input.value = ''; }}
      }});
      input.addEventListener('paste', function (ev) {{
        var t = (ev.clipboardData || window.clipboardData).getData('text');
        if (t && /[\u00d7;|\\n]/.test(t)) {{
          ev.preventDefault(); geoAdd(t); input.value = '';
        }}
      }});
      var ind = document.getElementById('indinput');
      if (ind) {{
        // A datalist pick fires `change`, not Enter — so choosing from the
        // dropdown with the mouse has to commit too, or the pill only
        // appears for people who type the whole name and press Enter.
        ind.addEventListener('change', function () {{
          if (ind.value.trim()) {{ indAdd(ind.value); ind.value = ''; }}
        }});
        ind.addEventListener('keydown', function (ev) {{
          if (ev.key === 'Enter' || ev.key === ',') {{
            ev.preventDefault(); indAdd(ind.value); ind.value = '';
          }} else if (ev.key === 'Backspace' && !ind.value && INDS.length) {{
            indDrop(INDS.length - 1);
          }}
        }});
        ind.addEventListener('blur', function () {{
          if (ind.value.trim()) {{ indAdd(ind.value); ind.value = ''; }}
        }});
      }}
      var ib = document.getElementById('indbox');
      if (ib) ib.addEventListener('click', function (ev) {{
        if (ev.target === ib && ind) ind.focus();
      }});
      var cv = document.getElementById('cvinput');
      if (cv) {{
        cv.addEventListener('keydown', function (ev) {{
          if (ev.key === 'Enter' || ev.key === ',') {{
            ev.preventDefault(); cvAdd(cv.value); cv.value = '';
          }} else if (ev.key === 'Backspace' && !cv.value && CONVS.length) {{
            cvDrop(CONVS.length - 1);
          }}
        }});
        cv.addEventListener('blur', function () {{
          if (cv.value.trim()) {{ cvAdd(cv.value); cv.value = ''; }}
        }});
      }}
      var box = document.getElementById('geobox');
      if (box) box.addEventListener('click', function (ev) {{
        if (ev.target === box) input.focus();
      }});
      geoRender();
    }}
    geoInit();

    // Each job's settings appear only when that job is on.
    function jobSync() {{
      var a = document.getElementById('do_audit');
      var c = document.getElementById('do_consent');
      document.getElementById('auditopts').classList.toggle('on', !!(a && a.checked));
      document.getElementById('consentopts').classList.toggle('on', !!(c && c.checked));
      var go = document.getElementById('gobtn');
      var note = document.getElementById('gonote');
      var on = (a && a.checked) + (c && c.checked ? 1 : 0);
      if (go) go.disabled = !on;
      if (!note) return;
      note.textContent = !on ? 'Pick at least one.'
        : (a && a.checked && c && c.checked) ? 'Full audit and consent check.'
        : (a && a.checked) ? 'Full audit only.' : 'Consent check only.';
    }}
    jobSync();

    // ORDER PICKER (kiri 12/31). Inside the launcher the parent window hands
    // over its client / order list, and a pick fills the form from it.
    var ORDERS = [];
    var PR_SYN = {{ 'PPC': ['ppc', 'paid search', 'google ads', 'sem'],
                   'PMax': ['pmax', 'performance max'],
                   'Meta': ['meta', 'facebook', 'instagram', 'social mirror'],
                   'BARCK+': ['barck'], 'WVID': ['wvid'], 'SEO': ['seo'],
                   'YouTube': ['youtube'], 'TikTok': ['tiktok'],
                   'LinkedIn': ['linkedin'], 'Amazon': ['amazon'],
                   'Mobile': ['mobile'] }};
    function oEsc(x) {{ return String(x || '').replace(/[&<>"']/g, function (c) {{
      return {{'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}}[c]; }}); }}
    function oShow() {{
      var q = document.getElementById('oq').value.trim().toLowerCase();
      var box = document.getElementById('olist');
      var hits = ORDERS.filter(function (o) {{
        return !q || (o.client || '').toLowerCase().indexOf(q) >= 0
          || (o.orders || []).some(function (x) {{ return String(x).indexOf(q) === 0; }});
      }}).slice(0, 8);
      var html = hits.map(function (o, i) {{
        var bits = [(o.orders || []).slice(0, 3).join(', '),
                    (o.products || []).slice(0, 4).join(', '), o.geo || '']
                   .filter(Boolean).join(' · ');
        return "<a href='#' data-i='" + ORDERS.indexOf(o) + "'><b>" + oEsc(cleanClient(o.client))
          + "</b><span>" + oEsc(bits) + "</span></a>";
      }}).join('');
      if (!html) {{
        if (!q) {{ box.classList.remove('on'); return; }}
        html = "<div class='onone'>Press Enter to scan " + oEsc(q) + "</div>";
      }}
      box.innerHTML = html;
      box.classList.add('on');
    }}
    function oPick(o) {{
      var set = function (sel, v) {{ var el = document.querySelector(sel); if (el && v) el.value = v; }};
      set('#cname', cleanClient(o.client));
      if (window.parent !== window && o.line) window.parent.postMessage({{ type: 'scanner:detail', line: o.line, order: (o.orders || [])[0] || '' }}, '*');
      var u = o.url || '';
      if (u && !/^https?:\/\//i.test(u)) u = 'https://' + u;
      set('#turl', u);
      set('[name=partner]', o.partner);
      if (o.geo) {{ MARKETS = []; var gp = document.getElementById('geopills'); if (gp) gp.innerHTML = ''; geoAdd(o.geo); }}
      if (o.industry) {{ INDS = []; var ip = document.getElementById('indpills'); if (ip) ip.innerHTML = ''; indAdd(o.industry); }}
      var prods = (o.products || []).join(' | ').toLowerCase(), on = [];
      document.querySelectorAll('#prrow .tg').forEach(function (b) {{
        var syn = PR_SYN[b.dataset.pr] || [b.dataset.pr.toLowerCase()];
        var hit = syn.some(function (w) {{ return prods.indexOf(w) >= 0; }});
        b.classList.toggle('on', hit); if (hit) on.push(b.dataset.pr);
      }});
      var ph = document.getElementById('consent_products'); if (ph) ph.value = on.join(',');
      document.getElementById('oq').value = '';
      document.getElementById('olist').classList.remove('on');
      document.getElementById('ofill').textContent = 'Filled from ' + cleanClient(o.client);
      moreSum(); accessAuto(); scanOpen();
    }}
    function moreSum() {{
      var bits = [];
      var pa = document.querySelector('[name=partner]'); if (pa && pa.value) bits.push(pa.value);
      if (typeof MARKETS !== 'undefined' && MARKETS.length) bits.push(MARKETS.length === 1 ? MARKETS[0] : MARKETS.length + ' areas');
      var pr = document.querySelectorAll('#prrow .tg.on').length; if (pr) bits.push(pr + (pr === 1 ? ' product' : ' products'));
      var el = document.getElementById('moresum'); if (el) el.textContent = bits.join(' · ');
    }}
    (function () {{
      var oq = document.getElementById('oq'), box = document.getElementById('olist');
      if (!oq) return;
      oq.addEventListener('input', oShow); oq.addEventListener('focus', oShow);
      oq.addEventListener('keydown', function (ev) {{ if (ev.key === 'Escape') box.classList.remove('on'); }});
      box.addEventListener('mousedown', function (ev) {{
        var a = ev.target.closest('a[data-i]'); if (!a) return;
        ev.preventDefault(); oPick(ORDERS[+a.dataset.i]);
      }});
      document.addEventListener('click', function (ev) {{ if (!ev.target.closest('#opick')) box.classList.remove('on'); }});
      document.addEventListener('change', moreSum); document.addEventListener('click', function () {{ setTimeout(moreSum, 0); }});
      window.addEventListener('message', function (ev) {{
        if (ev.source !== window.parent || !ev.data || ev.data.type !== 'scanner:clients') return;
        ORDERS = ev.data.rows || [];
      }});
      if (window.parent !== window) window.parent.postMessage({{ type: 'scanner:clients' }}, '*');
      moreSum();
    }})();

    function prefill(btn) {{
      var st = JSON.parse(btn.dataset.prefill);
      scanOpen(); var dm = btn.closest('details'); if (dm) dm.open = false;
      document.getElementById('scanform').scrollIntoView({{behavior: 'smooth', block: 'start'}});
      var f = document.getElementById('auditform');
      ['target_url', 'client_name', 'vertical', 'max_pages',
       'primary_conversion', 'partner',
       'implementation'].forEach(function (k) {{
        var el = f.querySelector('[name=' + k + ']')
              || document.querySelector('[name=' + k + ']');
        if (el && st[k] !== undefined && st[k] !== '') el.value = st[k];
      }});
      // Markets are pills now, so they are rebuilt rather than assigned. The
      // hidden field follows from them, never the other way round.
      MARKETS = [];
      var gi = document.getElementById('geoinput');
      if (gi) gi.value = '';
      if (st.primary_markets) geoAdd(st.primary_markets);
      // States last: restoring a saved list counts as a hand edit, so the
      // markets do not immediately overwrite what was chosen last time.
      // Products and conversion URLs are toggles and pills, so they are
      // rebuilt rather than assigned.
      var want = (st.consent_products || '').split(',')
                   .map(function (x) {{ return x.trim(); }}).filter(Boolean);
      document.querySelectorAll('#prrow .tg').forEach(function (b) {{
        b.classList.toggle('on', want.indexOf(b.dataset.pr) >= 0);
      }});
      var ph = document.getElementById('consent_products');
      if (ph) ph.value = want.join(',');
      INDS = [];
      if (st.consent_industries) indAdd(st.consent_industries);
      CONVS = [];
      if (st.conversion_urls) cvAdd(st.conversion_urls);
      if (st.consent_states) {{
        var cs = document.getElementById('cstates');
        if (cs) {{ cs.value = st.consent_states; STATES_TOUCHED = true; }}
        geoSyncStates();
      }}
      // Every checkbox the form owns, phases included. Restoring only two of
      // them is what silently turned "Ask the AI assistants" back off; a
      // partial restore is worse than none, because it looks like it worked.
      [['render_js', st.render_js], ['browser_ua', st.browser_ua],
       ['run_judgment', st.run_judgment], ['run_collectors', st.run_collectors],
       ['run_screenshots', st.run_screenshots], ['run_aivis', st.run_aivis],
       ['run_consent', st.run_consent], ['run_reputation', st.run_reputation],
       ['reuse_crawl', st.reuse_crawl]].forEach(
        function (p) {{
          if (p[1] === undefined) return;   // a run from before that box existed
          var el = document.querySelector('[name=' + p[0] + ']');
          if (el) el.checked = !!p[1];
        }});
      // WHICH JOB, NOT JUST WHICH PHASES.
      //
      // "Full audit" and "Consent check" sit ABOVE the phase list and were
      // the two boxes this function never touched — so Run again on a
      // consent-only run came back with Full audit ticked, because that is
      // the form's default and nothing overrode it. Every re-run of a consent
      // check was one unnoticed tick away from a 150-page crawl.
      var da = document.getElementById('do_audit');
      if (da && st.do_audit !== undefined) da.checked = !!st.do_audit;
      var dc = document.getElementById('do_consent');
      if (dc && st.run_consent !== undefined) dc.checked = !!st.run_consent;
      jobSync();   // opens the right settings panel and rewrites the note
      // The chosen properties need the dropdowns populated first, so run the
      // access check and apply them when it returns.
      //
      // GTM WAS NEVER IN HERE. Two of the three pickers were stashed and the
      // third was not, so a hand-picked container was dropped on every
      // re-run — and the operator had to find it again in a list of several
      // hundred, having already done that once.
      window._pendingProps = {{ gsc: st.gsc_property, ga4: st.ga4_property_id,
                               gtm: st.gtm_container }};
      // Land on the form with the client's name in view, and say what
      // happened — a button that silently changes a form 800px up the page
      // reads as a button that did nothing.
      var f2 = document.getElementById('auditform');
      if (f2) f2.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
      var nm = f2 && f2.querySelector('[name=client_name]');
      if (nm) nm.focus();
      var gn = document.getElementById('gonote');
      if (gn) {{
        gn.textContent = 'Settings loaded from ' + (st.client_name || 'that run')
          + ' — change anything, then Scan site.';
        gn.style.color = 'var(--blue)';
      }}
      if (st.gsc_property || st.ga4_property_id || st.gtm_container)
        checkAccess();
    }}

    function filterSel(which) {{
      var q = document.getElementById(which + 'filter').value.toLowerCase();
      var sel = document.getElementById(which + 'sel');
      var keep = sel.value;
      var rows = (sel._rows || []).filter(function (r) {{
        return !q || r.t.toLowerCase().indexOf(q) >= 0;
      }});
      fill(which, rows, keep);
      sel.size = q && rows.length > 1 ? Math.min(8, rows.length + 1) : 0;
    }}
    </script>
    """
    # NO BREADCRUMB HERE. A one-item trail reading "Site Scanner" directly
    # under a heading reading "Site Scanner" is not navigation — it is the
    # page name printed twice with a font change. The audit detail page keeps
    # its trail, because there the first item is a link back to this one.
    return _shell("Site Scanner", body, refresh=8 if running else None,
                  heading="Site Scanner",
                  sub="Crawls the whole site and grades it.",
                  # Amber in the tab for as long as anything is in flight.
                  tab="running" if running else None)


def _ext_version() -> str:
    """
    The extension version we are actually shipping, read off the manifest.

    It was typed into the install instructions as a literal and went stale
    three releases ago — so the one step whose whole job is "check you loaded
    the right thing" was telling people to look for a version that no longer
    exists. The zip is built from this same tree, so the manifest is the
    only honest source.
    """
    import json as _j, os as _os
    p = _os.path.join(_os.path.dirname(_os.path.dirname(
        _os.path.abspath(__file__))), "extension", "manifest.json")
    try:
        with open(p) as fh:
            return str(_j.load(fh).get("version") or "")
    except Exception:  # noqa: BLE001
        return ""


# HOW FAR THROUGH, NOT JUST WHETHER IT IS ALIVE.
#
# The page had two bars sweeping at once and neither said anything. A sweeping
# bar answers "is this still running"; the question people actually have while
# watching it is "how much longer", and the pipeline knows enough to answer.
#
# WHAT MAKES THIS HONEST RATHER THAN A CREEPING FAKE:
#
#   * The bands are the real phases, in the real order, and a run only ever
#     moves forward through them. The number cannot go backwards.
#   * Inside a band we interpolate only where there is something to count —
#     pages crawled against the cap, or the page number the consent walk
#     reports. Everywhere else the bar sits at the band's floor rather than
#     drifting, because a bar that moves on a timer is a lie with an
#     animation on it.
#   * The caption always says what the number is derived from, so a reader can
#     tell "17 of 40 pages" (measured) from "checking" (a position in a
#     pipeline). Those are different kinds of claim and they should not look
#     the same.
#
# It is an estimate of PROGRESS THROUGH THE WORK, never of elapsed time. Two
# clients' checking phases differ by minutes; neither is more or less done.
_BANDS = {"queued": (0, 4), "crawling": (4, 55), "checking": (55, 90),
          "scoring": (90, 99)}

# Sub-steps inside `checking`, in the order the worker runs them, as a
# fraction of that band. Matched on the progress line the worker already
# writes — one string per sub-step, which is what makes this readable rather
# than a guess.
_SUBSTEPS = (
    ("reusing the crawl", 0.00), ("running checkpoints", 0.05),
    ("assessing E-E-A-T", 0.15), ("Search Console", 0.30),
    ("collecting Analytics", 0.40), ("backlink profile", 0.50),
    ("Lighthouse", 0.60), ("keyword rankings", 0.68),
    ("consent scan", 0.75), ("cookie banner", 0.75),
    ("AI assistants", 0.85), ("public record", 0.92),
)


def _progress_pct(status, progress, done, target, consent_only=False):
    """
    (percent, caption) for the run's bar, or (None, "") when we cannot say.

    None is a real answer and gets the indeterminate bar: a status we have no
    band for is a status this function has not been taught, and inventing a
    number for it would be the exact failure it exists to avoid.
    """
    import re as _re
    band = _BANDS.get(status)
    if not band:
        return None, ""
    lo, hi = band
    frac, why = 0.0, status

    if status == "crawling" and target and done:
        frac = min(1.0, done / float(target))
        why = f"{done} of up to {target} pages"
    elif status == "checking":
        # The consent walk counts its own pages, and on a consent-only run
        # that walk IS the checking phase — so it gets the whole band rather
        # than the slice it would occupy in a full audit.
        # "consent scan — page 2 of 4" and "consent scan — page 2 of 4 — 1m 20s"
        # are the same position; the elapsed time is there to prove the run is
        # alive, not to move the bar. A bar that advanced on a clock would be
        # measuring patience rather than progress.
        m = _re.search(r"page (\d+) of (\d+)", progress)
        if m and int(m.group(2)):
            i, n = int(m.group(1)), int(m.group(2))
            why = f"page {i} of {n}"
            if consent_only:
                frac = i / float(n)
            else:
                s0 = 0.75
                frac = s0 + (0.10 * i / float(n))
        else:
            low = progress.lower()
            for needle, at in _SUBSTEPS:
                if needle.lower() in low:
                    frac, why = at, needle
                    break
            else:
                why = "checking"
    elif status == "scoring":
        why = "scoring"

    pct = int(round(lo + (hi - lo) * max(0.0, min(1.0, frac))))
    return max(1, min(99, pct)), why


def _conly_run(a) -> bool:
    """Was this run asked for as a consent scan only?"""
    import json as _j
    try:
        o = _j.loads(a.get("options") or "{}")
    except Exception:  # noqa: BLE001
        return False
    return isinstance(o, dict) and str(o.get("quick") or "") == "consent"


def _conv_urls_for(a) -> list:
    """The client's conversion URLs, for a capture that has to visit them."""
    import json as _j
    try:
        o = _j.loads(a.get("options") or "{}")
    except Exception:  # noqa: BLE001
        return []
    return list((o or {}).get("conversion_urls") or []) if isinstance(o, dict) else []


FUN_MSG = ["Shaking up your campaigns...", "Checking IDs at the door...", "Stirring, not shaking...",
           "Polishing the glassware...", "Chilling the glasses...", "Measuring the pour...", "Adding a twist of lemon...",
           "Counting the olives...", "Asking the bartender...", "Muddling the data...", "Straining out the pulp...",
           "Garnishing your ads...", "Making it extra dry...", "Reading the tab...", "One adtini, coming right up...",
           "Taste testing. For quality..."]


def audit_html(a):
    """Live status page shown while an audit is still running."""
    import json as _json
    order = ["queued", "crawling", "checking", "scoring", "ready"]
    cur = a["status"]
    idx = order.index(cur) if cur in order else 0
    # The rail keeps the same five stops for a consent-only run — the states
    # are real — but "crawling" describes fetching one page in a browser, and
    # naming it that had the reader waiting for 150.
    try:
        _oq = _json.loads(a.get("options") or "{}")
        if isinstance(_oq, dict) and str(_oq.get("quick") or "") == "consent":
            order = ["queued", "loading", "checking", "scoring", "ready"]
    except Exception:  # noqa: BLE001
        pass
    _nice = {"queued": "In line", "crawling": "Reading pages", "loading": "Loading",
             "checking": "Checking", "scoring": "Scoring", "ready": "Done"}
    marks = "".join(
        f"<span class='{'on' if i == idx else ('done' if i < idx else '')}'>{_nice.get(s, s)}</span>"
        for i, s in enumerate(order))

    if cur == "failed":
        inner = (f"<div class='card'><b style='color:var(--critical)'>Audit failed</b>"
                 f"<p class='sub'>{e(a.get('error'))}</p>"
                 f"</div>")
        refresh = None
    elif cur == "canceled":
        # Not an error page. Nothing went wrong; somebody decided this run was
        # not worth finishing, and the offer is to start it again cheaply -
        # from the stored pages, so the client's server is left alone.
        done = a.get("pages_crawled") or 0
        inner = (f"<div class='card'><b>Stopped</b>"
                 f"<p class='sub'>{e(a.get('progress') or 'stopped on request')}"
                 + (f" {done} pages were crawled before it stopped, and every "
                    f"checkpoint answered up to that point is kept."
                    if done else "")
                 + f"</p>"
                 f"<form method='post' action='/audits/{e(a['id'])}/rerun' "
                 f"style='margin-top:12px'>"
                 f"<input type='hidden' name='reuse_crawl' value='1'>"
                 f"<button class='btn' type='submit'>Run it again from the "
                 f"stored pages</button></form></div>")
        refresh = None
    elif cur == "needs_capture" and _conly_run(a):
        # A CONSENT RUN THAT GOT BLOCKED NEEDS THE CONSENT CAPTURE.
        #
        # This page offered the CRAWL capture to every blocked run, including
        # the consent-only ones — and that button runs the wrong job: it posts
        # pages to an endpoint that scores 322 checkpoints, so a consent scan
        # came back as a full audit nobody selected with the nine consent rows
        # still empty. Same screen, same handoff, the right button on it.
        from .ui_consent import _capture_panel as _cp, _PAGE_CSS as _pcss
        # Nothing is reported as a defect: a blocked crawl is a handoff. This
        # run asked for consent only, so the capture is the consent one.
        inner = (
            _pcss
            + _cp(a["id"], a["target_url"],
                  "Finish the scan from your Chrome.",
                  heading="This site blocks our scanner",
                  extra_urls=_conv_urls_for(a)))
        refresh = None
    elif cur == "needs_capture":
        # One button, no copying. The extension's content script finds
        # #vici-capture, reads the id and target off it, and wires the button
        # straight to the worker — so the operator never moves an audit id
        # between two tabs by hand. If the extension is not installed the
        # button stays hidden and the manual instructions are what is left.
        from .ui_consent import ext_steps, EXT_CSS, ext_show_js
        inner = (
            f"<div class='card' id='vici-capture' "
            f"data-audit-id='{e(a['id'])}' data-target='{e(a['target_url'])}'>"
            f"<b style='font-size:15px'>This site blocks our scanner</b>"
            f"<p class='sm' style='color:var(--ink2);margin:5px 0 0'>Finish the scan from your own Chrome.</p>"
            f"<p style='margin:12px 0 0'><button id='vici-capture-go' class='btn' type='button'>"
            f"Scan in my browser</button></p>"
            f"<div id='vici-capture-manual'>{ext_steps()}</div>"
            f"<p class='xnote'>Takes a few minutes. This page reloads when it's done.</p></div>"
            + EXT_CSS + ext_show_js('vici-capture', 'vici-capture-go', 'vici-capture-manual'))
        refresh = None
    else:
        # Determinate where we can be, honest where we can't. Page counts only
        # exist during the crawl; once checks start there is no meaningful
        # fraction to show, so the rail goes indeterminate rather than
        # inventing a percentage that creeps.
        # Options have been double-encoded by a caller before now, so a decode
        # can legitimately hand back a string. Anything that isn't a dict means
        # "no page target" — the rail goes indeterminate, which is correct.
        opts = a.get("options") or {}
        for _ in range(2):
            if isinstance(opts, str):
                try:
                    opts = _json.loads(opts)
                except Exception:
                    opts = {}
        if not isinstance(opts, dict):
            opts = {}
        done = a.get("pages_crawled") or 0
        target = int(opts.get("max_pages") or 0)
        pct, detail = _progress_pct(cur, a.get("progress") or "", done, target,
                                    _conly_run(a))
        if pct is None:
            rail = "<div class='rail-p indet'><i></i></div>"
        else:
            rail = f"<div class='rail-p' data-tip='{pct}%'><i style='width:{pct}%'></i></div>"
        # Is anything still working on this?
        #
        # The worker stamps heartbeat_at on every step. If that stopped moving
        # several minutes ago, the run is not slow — its container is gone, and
        # the honest thing is to say so and offer the rerun rather than spin a
        # spinner at someone indefinitely. Runs from before this build have no
        # heartbeat at all, so a missing value means "unknown", never "dead".
        hb = a.get("heartbeat_at")
        stale = bool(hb) and (_time.time() - float(hb)) > STALE_AFTER_S
        if stale and a.get("cancel_at"):
            # ASKED TO STOP, AND THEN INTERRUPTED.
            #
            # Without this the stall detector wins and the page reports "this
            # run has stopped responding" - which reads as a fault, on a run
            # the person deliberately ended. Pressing Stop again closes the
            # row outright; the API sees the dead heartbeat and does not wait.
            inner = (f"<div class='card'><b>Stopping</b>"
                     f"<p class='sub'>This run was interrupted before it could "
                     f"stop cleanly - most often a deploy going out mid-scan. "
                     f"Everything answered before that point is kept.</p>"
                     f"<form method='post' action='/audits/{e(a['id'])}/stop' "
                     f"style='margin-top:12px'>"
                     f"<button class='btn' type='submit'>Close it out"
                     f"</button></form></div>")
            refresh = None
        elif stale:
            mins = int((_time.time() - float(hb)) // 60)
            # Usually a deploy or a recycled instance, not the site. The rerun
            # reuses stored pages, so the client's server is left alone.
            inner = (rail + f"<div class='marks'>{marks}</div>"
                     f"<div class='card' style='margin-top:16px'>"
                     f"<b>This run stopped responding</b>"
                     f"<p class='sub'>No progress in {mins} minutes.</p>"
                     f"<form method='post' action='/audits/{e(a['id'])}/rerun' "
                     f"style='margin-top:12px'>"
                     f"<input type='hidden' name='reuse_crawl' value='1'>"
                     f"<button class='btn' type='submit'>Run it again</button></form></div>")
            refresh = None
        else:
            # STOP, WHERE THE RUN IS.
            #
            # There was no way to end a run except waiting for it or deleting
            # the row, and deleting takes the findings with it. The button
            # writes a flag the worker reads at its next progress step; the
            # copy says that rather than implying an instant kill, because a
            # control that claims to be immediate and takes ten seconds reads
            # as broken.
            stopping = bool(a.get("cancel_at"))
            act = ("<p class='sub' style='margin-top:12px'><b>Stopping...</b></p>" if stopping else
                   f"<form method='post' action='/audits/{e(a['id'])}/stop' "
                   f"style='margin-top:12px'>"
                   f"<button class='btn ghost' type='submit' data-tip='Keeps what is done so far'>Stop"
                   f"</button></form>")
            # HOW LONG IT HAS BEEN SAYING THAT.
            #
            # "been stuck on this page a while - does something seem broken?"
            # The message was true, the run was alive, and the page still could
            # not answer the question - because a status with no age on it
            # reads the same at ten seconds and at nine minutes. Until the
            # stall detector fires at STALE_AFTER_S there was NOTHING on screen
            # that changed, so the only way to tell a working run from a dead
            # one was to wait out the ten minutes and see.
            #
            # The age is always shown, so the reader can watch it reset instead
            # of inferring progress from a spinner that spins either way. Past
            # a couple of minutes it also says what long looks like for this
            # phase, because "4 minutes" only means something next to a normal.
            _age = int(_time.time() - float(hb)) if hb else None
            if _age is None or _age < 90:
                since = ""
            else:
                _m = _age // 60
                since = (f"<span class='sm' style='color:var(--warning)'>"
                         f"updated {_m} minute{'s' if _m != 1 else ''} ago"
                         f"</span>")
            # A SENTENCE NOBODY READS TWICE.
            #
            # "A consent check loads the site in a browser, clicks the banner
            # and watches what fires — usually under a minute, longer on a
            # site with many pages to walk" is true, and it is three lines of
            # explanation under a status line that already says what is
            # happening. Somebody watching a progress page wants one thing:
            # to know it is alive. The bar below says that in no words.
            # Slow steps on their own: AI assistants, reputation, screenshots.
            # A consent check waits for each page to go quiet. The page
            # refreshes itself; the run is marked stopped after STALE_AFTER_S.
            _slow = ("<p class='sub'>Still going. Some steps take a few minutes.</p>"
                     if _age is not None and _age >= 120 else "")
            _prog = a.get("progress") or cur
            if _prog in ("queued", "waiting for a worker"):
                _prog = "In line, starting soon"
            # kiri 1/2: the launcher's loading lines (BAR_MSG in its index.html), a new one every 3 s
            import time as _t
            _fun = FUN_MSG[int(_t.time() / 3) % len(FUN_MSG)]
            inner = (rail + f"<div class='marks'>{marks}</div>"
                     f"<div class='card' style='margin-top:16px'>"
                     f"<span class='spin'></span> <b>{e(_prog)}</b>"
                     f"&nbsp; {since}"
                     f"<p class='sub' id='funmsg'>{e(_fun)}</p>"
                     f"{_slow}{act}</div>"
                     f"<script>(function(){{var M={_json.dumps(FUN_MSG)},n=document.getElementById('funmsg'),"
                     f"i=M.indexOf(n.textContent);setInterval(function(){{i=(i+1)%M.length;n.textContent=M[i];}},3000);}})()</script>")
            # Six seconds, not four. Every refresh is a full page render and a
            # fresh database connection, and the phase this page is most often
            # watching is now the longest one in the run.
            refresh = 6

    body = (f"<div class='sub'><a class='curl' href='{e(a['target_url'])}' target='_blank' "
            f"rel='noopener'>{e(_host(a['target_url']))}</a></div>{inner}")
    return _shell(f"{a['client_name']} — running", body, refresh=refresh,
                  heading=a["client_name"],
                  sub=("Crawling. Go stretch, it'll be a few minutes." if cur in ("queued", "crawling", "checking", "scoring") and not stale else ""),
                  crumbs=[("Site Scanner", "/"), (a["client_name"], None)],
                  tab="running" if cur in ("queued", "crawling", "checking",
                                           "scoring") and not stale else None)

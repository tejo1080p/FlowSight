"""FlowSight design: Swiss minimal.

Typography and a 12-column grid do the work. No cards, no shadows, no rounded corners. Sections are separated by a 2 px
rule and whitespace. Red is used only to mean something (the latest data point, a severity, the active nav item).
"""

from __future__ import annotations

import html as _html
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from nicegui import app, context, ui

TOKENS = {
    "light": {
        "bg": "#FFFFFF",
        "surface": "#FFFFFF",
        "text": "#111111",
        "text2": "#6B6B6B",
        "rule": "#111111",
        "hair": "#E5E5E5",
        "accent": "#E30613",
    },
    "dark": {
        "bg": "#0A0A0A",
        "surface": "#0A0A0A",
        "text": "#F2F2F2",
        "text2": "#9A9A9A",
        "rule": "#F2F2F2",
        "hair": "#2A2A2A",
        "accent": "#FF3B30",
    },
}
GREYS = {"light": ["#111111", "#6B6B6B", "#B5B5B5"], "dark": ["#F2F2F2", "#9A9A9A", "#5A5A5A"]}
FONT_URL = (
    "https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;600&family=JetBrains+Mono:wght@400;500&display=swap"
)


@dataclass
class NavItem:
    path: str
    label: str


@dataclass
class ProductConfig:
    name: str
    nav: list[NavItem]
    github_url: str
    guide_url: str
    about_problem: str
    about_mermaid: str
    about_stack: list[str]
    about_results: list[tuple[str, str]] = field(default_factory=list)  # (label, value)


_CFG: ProductConfig | None = None


def configure(cfg: ProductConfig) -> None:
    global _CFG
    _CFG = cfg


def cfg() -> ProductConfig:
    assert _CFG is not None, "call theme.configure() at startup"
    return _CFG


CSS = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="__FONT_URL__" rel="stylesheet">
<style>
:root { --bg:__L_bg__; --text:__L_text__; --text2:__L_text2__; --rule:__L_rule__; --hair:__L_hair__; --accent:__L_accent__;
  --sans:'Inter Tight','Helvetica Neue',Arial,sans-serif; --mono:'JetBrains Mono',ui-monospace,Consolas,monospace; }
body.body--dark { --bg:__D_bg__; --text:__D_text__; --text2:__D_text2__; --rule:__D_rule__; --hair:__D_hair__; --accent:__D_accent__; }
html, body { background:var(--bg) !important; color:var(--text); font-family:var(--sans); font-size:16px;
  font-weight:400; -webkit-font-smoothing:antialiased; }
.q-page, .q-layout, .nicegui-content { background:var(--bg); }
.nicegui-content { max-width:1200px; margin:0 auto; width:100%; padding:0 24px 96px; gap:0; align-items:stretch;
  animation:fade 150ms ease-out both; }
@keyframes fade { from { opacity:0; } to { opacity:1; } }
@media (max-width:599px) { .nicegui-content { padding:0 16px 64px; } }
.mono, code, pre { font-family:var(--mono) !important; }
.num { font-variant-numeric:tabular-nums; }
.text2 { color:var(--text2); } .text1 { color:var(--text); } .red { color:var(--accent); }
.w600 { font-weight:600; }
.t13 { font-size:13px; } .t16 { font-size:16px; } .t20 { font-size:20px; } .t32 { font-size:32px; line-height:1.15; }
.t48 { font-size:48px; line-height:1.05; } .t72 { font-size:72px; line-height:1; }
.t32, .t48, .t72, .t20 { letter-spacing:-0.02em; font-weight:600; }
@media (max-width:599px) { .t72 { font-size:52px; } .t48 { font-size:36px; } .t32 { font-size:26px; } }
.label { font-size:12px; letter-spacing:0.08em; text-transform:uppercase; color:var(--text2); font-weight:600; }

/* top bar */
.q-header { background:var(--bg) !important; color:var(--text); border-bottom:2px solid var(--rule); box-shadow:none !important; }
.topbar { max-width:1200px; margin:0 auto; width:100%; padding:14px 24px 0; display:flex; flex-wrap:wrap;
  align-items:flex-end; column-gap:32px; row-gap:6px; }
@media (max-width:599px) { .topbar { padding:12px 16px 0; } }
.wordmark { font-size:22px; font-weight:600; letter-spacing:-0.03em; color:var(--text); text-decoration:none; padding-bottom:12px; }
.nav { position:relative; display:flex; gap:28px; margin-left:auto; overflow-x:auto; scrollbar-width:none; max-width:100%; }
.nav::-webkit-scrollbar { display:none; }
.nav-link { color:var(--text2); text-decoration:none; font-size:16px; font-weight:600; padding:0 0 12px; white-space:nowrap; }
.nav-link:hover, .nav-link.active { color:var(--text); }
.nav-underline { position:absolute; left:0; bottom:0; height:2px; width:0; background:var(--accent); transition:left 150ms ease-out, width 150ms ease-out; }
.topbar-tools { display:flex; gap:20px; padding-bottom:12px; }
.linkbtn { background:none; border:0; padding:0; color:var(--text2); font:600 13px var(--sans); letter-spacing:0.04em; cursor:pointer; text-transform:uppercase; }
.linkbtn:hover { color:var(--text); }
@media (max-width:760px) { .topbar-tools { order:2; margin-left:auto; } .nav { order:3; width:100%; margin-left:0; } .wordmark { order:1; } }

/* grid */
.g12 { display:grid; grid-template-columns:repeat(12, minmax(0,1fr)); column-gap:24px; row-gap:32px; width:100%; }
.s12 { grid-column:span 12; } .s8 { grid-column:span 8; } .s6 { grid-column:span 6; } .s4 { grid-column:span 4; } .s3 { grid-column:span 3; }
@media (max-width:1023px) { .s3 { grid-column:span 6; } .s4 { grid-column:span 12; } .s6, .s8 { grid-column:span 12; } }
@media (max-width:599px) { .s3 { grid-column:span 12; } }
.sec { width:100%; padding-top:14px; border-top:2px solid var(--rule); margin-top:56px; }
.g12 .sec { margin-top:0; }
.sec-first { margin-top:32px; border-top:0; padding-top:0; }
.sec-title { font-size:12px; letter-spacing:0.08em; text-transform:uppercase; font-weight:600; margin:0 0 4px; color:var(--text); }
.sec-sub { font-size:13px; color:var(--text2); margin:0 0 20px; }
.col-rule { border-left:1px solid var(--hair); padding-left:24px; }
@media (max-width:1023px) { .col-rule { border-left:0; padding-left:0; border-top:1px solid var(--hair); padding-top:16px; } }
.hair { border-top:1px solid var(--hair); }
.figure { border-top:2px solid var(--rule); padding-top:12px; min-width:0; }
.sec .figure { border-top:0; padding-top:0; }
.figure .big { font-size:72px; line-height:1; letter-spacing:-0.03em; font-weight:600; font-variant-numeric:tabular-nums; margin:10px 0 10px; white-space:nowrap; }
.figure .big small { font-size:28px; letter-spacing:-0.01em; margin:0 2px; font-weight:600; }
.figure .sub { font-size:13px; color:var(--text2); line-height:1.4; }
@media (max-width:599px) { .sec .figure { border-top:0; padding-top:0; }
.figure .big { font-size:52px; } }

/* inputs: one underlined line, no boxes */
.q-field--standard .q-field__control:before, .q-field--standard .q-field__control:after { border-radius:0; }
.q-field__control, .q-field__native, .q-field__label, .q-field__marginal, .q-field__bottom { color:var(--text) !important; }
.q-field__label { color:var(--text2) !important; }
.q-field--standard .q-field__control:before { border-bottom:1px solid var(--rule); }
.q-field--standard.q-field--focused .q-field__control:after { background:var(--accent); height:2px; transform:none; }
.ask-input input { font-size:24px; letter-spacing:-0.01em; font-family:var(--sans); }
.ask-input .q-field__control { height:56px; }
.q-field__bottom { color:var(--accent) !important; }
.q-btn { border-radius:0; text-transform:none; font-weight:600; letter-spacing:0; }
body .q-btn.solid.text-white, body .q-btn.solid { color:var(--bg) !important; }
.q-btn.solid { background:var(--text) !important; color:var(--bg) !important; padding:10px 22px; }
body .q-btn.plain, body .q-btn.plain.text-primary { color:var(--text) !important; }
.q-btn.plain .q-btn__content { border-bottom:1px solid var(--text); padding-bottom:1px; }
a.textlink, .textlink { color:var(--text); text-decoration:none; border-bottom:1px solid var(--text); cursor:pointer; }
a.textlink:hover, .textlink:hover { border-bottom-color:var(--accent); }
.row-link { display:flex; gap:14px; align-items:baseline; width:100%; padding:10px 0; border-top:1px solid var(--hair); background:none;
  border-left:0; border-right:0; border-bottom:0; color:var(--text); font:400 16px var(--sans); text-align:left; cursor:pointer; }
.row-link:last-child { border-bottom:1px solid var(--hair); }
.row-link:hover .row-text { text-decoration:underline; text-underline-offset:3px; }
.row-link .idx { font-size:12px; color:var(--text2); font-variant-numeric:tabular-nums; min-width:22px; }
.row-link.on { font-weight:600; }
.q-tabs { color:var(--text2); } .q-tab { text-transform:none; font-weight:600; border-radius:0; }
.q-tab--active { color:var(--text); }
.q-tabs__content .q-tab__indicator { height:2px; color:var(--accent); }
:focus-visible { outline:2px solid var(--accent) !important; outline-offset:2px; }

/* markers (severity, status): a square, not a pill */
.marker { display:inline-flex; align-items:center; gap:8px; font-size:12px; letter-spacing:0.08em; text-transform:uppercase; font-weight:600; white-space:nowrap; }
.marker i { width:10px; height:10px; display:inline-block; background:var(--text2); }
.marker-danger { color:var(--accent); } .marker-danger i { background:var(--accent); }
.marker-warning { color:var(--text); } .marker-warning i { background:transparent; border:2px solid var(--text); }
.marker-success i, .marker-neutral i, .marker-accent i { background:var(--text2); }
.marker-success, .marker-neutral, .marker-accent { color:var(--text2); }

/* answer */
.steps .step { display:flex; gap:14px; align-items:baseline; padding:6px 0; border-top:1px solid var(--hair); font-size:14px; }
.steps .step .n { font-size:12px; color:var(--text2); min-width:22px; font-variant-numeric:tabular-nums; }
.steps .step .name { white-space:nowrap; min-width:118px; }
.steps .step .d { color:var(--text2); font-size:13px; flex:1 1 auto; min-width:0; }
.steps .step .ms { margin-left:auto; white-space:nowrap; font-variant-numeric:tabular-nums; color:var(--text2); }
@media (max-width:599px) { .steps .step { flex-wrap:wrap; } .steps .step .d { flex-basis:100%; order:5; padding-left:36px; } .steps .step .name { min-width:0; } }
.steps .step.warn .n, .steps .step.error .n, .steps .step.error .name { color:var(--accent); }
.steps .step.running .ms { color:var(--text); }
.code-block { font-family:var(--mono); font-size:12.5px; line-height:1.55; white-space:pre-wrap; word-break:break-word; color:var(--text); margin:0; }
.keypoint { display:flex; gap:14px; padding:10px 0; border-top:1px solid var(--hair); font-size:16px; line-height:1.45; }
.keypoint .n { font-size:12px; color:var(--text2); min-width:22px; padding-top:4px; font-variant-numeric:tabular-nums; }
.skel { background:var(--hair); width:100%; }
.markdown-body, .nicegui-markdown { color:var(--text); font-family:var(--sans); }
.nicegui-markdown h1 { font-size:32px; letter-spacing:-0.02em; font-weight:600; line-height:1.15; margin:0 0 16px; }
.nicegui-markdown h2 { font-size:12px; letter-spacing:0.08em; text-transform:uppercase; font-weight:600; border-top:2px solid var(--rule); padding-top:12px; margin:32px 0 10px; }
.nicegui-markdown p, .nicegui-markdown li { line-height:1.55; }
.nicegui-markdown table { border-collapse:collapse; width:100%; font-variant-numeric:tabular-nums; font-size:14px; }
.nicegui-markdown th, .nicegui-markdown td { border:0; border-top:1px solid var(--hair); padding:7px 12px 7px 0; text-align:left; }
.nicegui-markdown th { font-size:12px; letter-spacing:0.08em; text-transform:uppercase; color:var(--text2); border-top:2px solid var(--rule); }

/* dialogs and drawers */
.q-dialog__inner > .q-card, .sharp { background:var(--bg) !important; color:var(--text); border:2px solid var(--rule); border-radius:0 !important; box-shadow:none !important; }
.side-panel { width:min(480px,100vw); height:100vh; max-height:100vh !important; overflow-y:auto; border-width:0 0 0 2px; padding:24px; }
.q-notification { border:1px solid var(--rule); border-radius:0; box-shadow:none; }
.q-tooltip { background:var(--text); color:var(--bg); border-radius:0; font-size:12px; max-width:320px; }
.q-menu { background:var(--bg); color:var(--text); border:1px solid var(--rule); border-radius:0; box-shadow:none; }

/* tables (AG Grid) */
.ag-theme-quartz, .ag-theme-quartz-dark { --ag-font-family:'Inter Tight','Helvetica Neue',Arial,sans-serif; --ag-font-size:14px;
  --ag-background-color:var(--bg); --ag-foreground-color:var(--text); --ag-header-background-color:var(--bg);
  --ag-header-foreground-color:var(--text2); --ag-border-color:var(--hair); --ag-row-border-color:var(--hair);
  --ag-odd-row-background-color:var(--bg); --ag-row-hover-color:color-mix(in srgb, var(--text) 5%, transparent);
  --ag-wrapper-border-radius:0; --ag-secondary-foreground-color:var(--text2); --ag-input-focus-border-color:var(--accent);
  --ag-header-height:40px; --ag-row-height:38px; --ag-cell-horizontal-padding:10px; }
.ag-root-wrapper { background:var(--bg) !important; border:0 !important; color:var(--text); border-radius:0 !important; }
.ag-header, .ag-paging-panel, .ag-row, .ag-cell { background:var(--bg); color:var(--text); border-color:var(--hair) !important; }
.ag-header { border-bottom:2px solid var(--rule) !important; }
.ag-header-row, .ag-header-viewport, .ag-header-container, .ag-header-cell { background:var(--bg) !important; }
.ag-header-cell-text { color:var(--text2); font-weight:600; font-size:11px; letter-spacing:0.08em; text-transform:uppercase; }
.ag-row-hover .ag-cell { background:color-mix(in srgb, var(--text) 5%, transparent); }
.ag-right-aligned-cell, .ag-cell.num { font-variant-numeric:tabular-nums; }
.ag-cell { cursor:default; } .clickable-rows .ag-cell { cursor:pointer; }
.ag-header-cell-filter-button { opacity:0; transition:opacity 150ms; } .ag-header-cell:hover .ag-header-cell-filter-button, .ag-header-cell:focus-within .ag-header-cell-filter-button { opacity:1; }
.ag-paging-panel { font-size:13px; color:var(--text2); }
.hair-list > div { border-top:1px solid var(--hair); padding:10px 0; }
.hair-list > div:last-child { border-bottom:1px solid var(--hair); }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration:0.01ms !important; animation-iteration-count:1 !important; transition-duration:0.01ms !important; }
}
</style>
"""


def _css() -> str:
    out = CSS.replace("__FONT_URL__", FONT_URL)
    for mode, prefix in (("light", "L"), ("dark", "D")):
        for k, v in TOKENS[mode].items():
            out = out.replace(f"__{prefix}_{k}__", v)
    return out


NAV_JS = """
(() => {
  const nav = document.querySelector('.nav'); if (!nav) return;
  const u = nav.querySelector('.nav-underline'); const a = nav.querySelector('.nav-link.active');
  if (!u) return;
  const place = (el) => { u.style.left = el.offsetLeft + 'px'; u.style.width = el.offsetWidth + 'px'; };
  const prev = sessionStorage.getItem('fs_nav');
  if (a && prev) { const p = JSON.parse(prev); u.style.transition = 'none'; u.style.left = p.l + 'px'; u.style.width = p.w + 'px';
    u.getBoundingClientRect(); u.style.transition = ''; }
  if (a) { requestAnimationFrame(() => { place(a); sessionStorage.setItem('fs_nav', JSON.stringify({l: a.offsetLeft, w: a.offsetWidth})); }); }
  else { sessionStorage.removeItem('fs_nav'); }
})();
"""


def is_dark() -> bool:
    try:
        return bool(app.storage.user.get("dark", False))
    except RuntimeError:
        return False


# ---------- themed charts: rebuilt when the theme toggles
def _charts() -> list[tuple[Any, Callable[[], dict]]]:
    return context.client.__dict__.setdefault("_themed_charts", [])


def chart_colors() -> dict[str, str]:
    mode = "dark" if is_dark() else "light"
    t = TOKENS[mode]
    return {**t, "greys": GREYS[mode]}


def base_chart(x_name: str = "", y_name: str = "") -> dict:
    c = chart_colors()
    axis = {
        "axisLine": {"lineStyle": {"color": c["rule"], "width": 1}},
        "axisTick": {"show": False},
        "axisLabel": {"color": c["text2"], "fontSize": 12},
        "splitLine": {"lineStyle": {"color": c["hair"]}},
        "nameTextStyle": {"color": c["text2"], "fontSize": 12},
    }
    return {
        "backgroundColor": "transparent",
        "textStyle": {"fontFamily": "Inter Tight, Helvetica Neue, Arial, sans-serif", "color": c["text"]},
        "color": c["greys"],
        "grid": {"left": 8, "right": 56, "top": 28, "bottom": 28, "containLabel": True},
        "tooltip": {
            "trigger": "axis",
            "backgroundColor": c["bg"],
            "borderColor": c["rule"],
            "borderWidth": 1,
            "padding": [6, 10],
            "textStyle": {"color": c["text"], "fontSize": 12},
            "extraCssText": "border-radius:0; box-shadow:none;",
        },
        "legend": {
            "textStyle": {"color": c["text2"]},
            "top": 0,
            "right": 0,
            "icon": "rect",
            "itemWidth": 12,
            "itemHeight": 2,
        },
        "xAxis": {
            "type": "category",
            "name": x_name,
            "nameLocation": "middle",
            "nameGap": 28,
            **axis,
            "splitLine": {"show": False},
        },
        "yAxis": {"type": "value", "name": y_name, "nameGap": 12, **axis, "axisLine": {"show": False}},
    }


def themed_chart(build: Callable[[], dict], height: str = "320px") -> Any:
    chart = ui.echart(build()).classes("w-full").style(f"height: {height}")
    _charts().append((chart, build))
    return chart


def _apply_dark(dark: bool) -> None:
    app.storage.user["dark"] = dark
    context.client.__dict__["_dark_mode"].set_value(dark)
    for chart, build in list(_charts()):
        try:
            chart.options.clear()
            chart.options.update(build())
            chart.update()
        except Exception:
            pass


# ---------- components
def button(*args: Any, **kwargs: Any) -> ui.button:
    """A Quasar button without its brand colours, so the .solid / .plain / .linkbtn classes control the colour."""
    kwargs.setdefault("color", None)
    return ui.button(*args, **kwargs)


def marker_html(text: str, kind: str = "neutral") -> str:
    return f'<span class="marker marker-{kind}"><i></i>{_html.escape(str(text))}</span>'


def pill(text: str, kind: str = "neutral") -> ui.html:
    return ui.html(marker_html(text, kind), sanitize=False)


pill_html = marker_html  # name kept for the tables that embed it


def figure(
    label: str,
    value: float | None,
    *,
    prefix: str = "",
    suffix: str = "",
    decimals: int = 0,
    sub: str = "",
    tooltip: str = "",
) -> ui.element:
    """A giant numeral with a small uppercase label above and a one-line comparison below."""
    with ui.element("div").classes("figure") as box:
        with ui.row().classes("items-center gap-2 no-wrap"):
            ui.label(label).classes("label")
            if tooltip:
                ui.icon("info", size="14px").classes("text2").tooltip(tooltip).props(f'aria-label="{tooltip}"')
        shown = "n/a" if value is None else f"{value:,.{decimals}f}"
        pre = f"<small>{_html.escape(prefix)}</small>" if prefix and value is not None else ""
        suf = f"<small>{_html.escape(suffix)}</small>" if suffix and value is not None else ""
        ui.html(f'<div class="big">{pre}{shown}{suf}</div>', sanitize=False)
        if sub:
            ui.html(f'<div class="sub">{_html.escape(sub)}</div>', sanitize=False)
    return box


def skeleton(height: int = 120, rows: int = 1) -> ui.column:
    with ui.column().classes("w-full gap-2") as col:
        for _ in range(rows):
            ui.element("div").classes("skel").style(f"height: {height}px")
    return col


def empty_state(
    message: str, action_label: str | None = None, on_action: Callable | None = None, icon: str = "inbox"
) -> ui.column:
    with ui.column().classes("w-full items-start gap-3 py-8") as col:
        ui.label(message).classes("t20 text2").style("font-weight:400; letter-spacing:-0.01em; max-width:640px")
        if action_label and on_action:
            button(action_label, on_click=on_action).props("flat no-caps").classes("plain")
    return col


def error_state(message: str, on_retry: Callable | None = None) -> ui.column:
    with ui.column().classes("w-full items-start gap-3 py-8") as col:
        ui.label(message).classes("t20").style("font-weight:400; letter-spacing:-0.01em; max-width:640px")
        if on_retry:
            button("Try again", on_click=on_retry).props("flat no-caps").classes("plain")
    return col


@contextmanager
def section(title: str, subtitle: str = "", first: bool = False) -> Iterator[None]:
    """A block introduced by a 2 px rule and a small uppercase title."""
    with ui.element("section").classes("sec" + (" sec-first" if first else "")):
        ui.html(f'<h2 class="sec-title">{_html.escape(title)}</h2>', sanitize=False)
        if subtitle:
            ui.html(f'<p class="sec-sub">{_html.escape(subtitle)}</p>', sanitize=False)
        yield


def aggrid(
    rows: list[dict],
    columns: list[dict],
    *,
    height: str = "420px",
    html_cols: list[int] | None = None,
    on_row_click: Callable | None = None,
    page_size: int = 20,
) -> Any:
    for c in columns:
        c.setdefault("sortable", True)
        c.setdefault("filter", True)
        c.setdefault("resizable", True)
        if c.pop("numeric", False):
            c["headerClass"] = "ag-right-aligned-header"
            c["cellClass"] = ["ag-right-aligned-cell", "num"]
            c.setdefault("filter", "agNumberColumnFilter")
    grid = ui.aggrid(
        {
            "columnDefs": columns,
            "rowData": rows,
            "pagination": True,
            "paginationPageSize": page_size,
            "paginationPageSizeSelector": [10, 20, 50, 100],
            "animateRows": False,
            "defaultColDef": {"minWidth": 90, "flex": 1},
        },
        html_columns=html_cols or [],
        theme="quartz",
    ).classes("w-full" + (" clickable-rows" if on_row_click else ""))
    grid.style(f"height: {height}")
    if on_row_click:
        grid.on("cellClicked", lambda e: on_row_click(e.args.get("data", {})))
    return grid


def side_panel() -> tuple[ui.dialog, ui.column]:
    """A right-hand drawer (Quasar dialog anchored right)."""
    dialog = ui.dialog().props('position="right" transition-show="slide-left" transition-hide="slide-right"')
    with dialog, ui.card().classes("sharp side-panel gap-4"):
        body = ui.column().classes("w-full gap-4")
    return dialog, body


# ---------- app shell
def _about_dialog() -> ui.dialog:
    c = cfg()
    with ui.dialog() as dialog, ui.card().classes("sharp p-6 gap-4").style("width: min(760px, 96vw); max-width: 96vw"):
        with ui.row().classes("w-full items-center justify-between no-wrap"):
            ui.label(f"About {c.name}").classes("t20")
            button("Close", on_click=dialog.close).props("flat no-caps dense aria-label=Close").classes("plain")
        ui.label(c.about_problem).classes("t16 text1").style("line-height: 1.55")
        ui.label("Architecture").classes("label")
        ui.mermaid(c.about_mermaid).classes("w-full")
        ui.label("Tech stack").classes("label")
        ui.label(" · ".join(c.about_stack)).classes("t16 text1")
        if c.about_results:
            ui.label("Measured results").classes("label")
            with ui.row().classes("gap-8 w-full"):
                for label, value in c.about_results:
                    with ui.column().classes("gap-0"):
                        ui.label(value).classes("t32 num")
                        ui.label(label).classes("text2 t13")
        with ui.row().classes("gap-6"):
            ui.link("View on GitHub", c.github_url, new_tab=True).classes("textlink")
            ui.link("Read the guide", c.guide_url, new_tab=True).classes("textlink")
    return dialog


@contextmanager
def page_shell(active: str, title: str, description: str) -> Iterator[None]:
    c = cfg()
    ui.add_head_html(_css())
    ui.colors(
        primary="var(--text)",
        positive="var(--text)",
        negative="var(--accent)",
        warning="var(--text)",
        info="var(--text)",
    )
    dark = is_dark()
    context.client.__dict__["_dark_mode"] = ui.dark_mode(dark)
    ui.page_title(f"{title} · {c.name}")
    about = _about_dialog()

    with ui.header(fixed=False).classes("q-pa-none"):
        with ui.element("div").classes("topbar"):
            ui.link(c.name, "/").classes("wordmark").props('aria-label="FlowSight home"')
            with ui.element("nav").classes("nav").props('aria-label="Main"'):
                for item in c.nav:
                    link = ui.link(item.label, item.path).classes(
                        "nav-link" + (" active" if item.path == active else "")
                    )
                    if item.path == active:
                        link.props('aria-current="page"')
                ui.element("span").classes("nav-underline")
            with ui.element("div").classes("topbar-tools"):
                toggle = (
                    button("Dark" if not dark else "Light").props("flat no-caps dense unelevated").classes("linkbtn")
                )
                toggle.props('aria-label="Switch between light and dark theme"')

                def flip() -> None:
                    new = not is_dark()
                    _apply_dark(new)
                    toggle.set_text("Light" if new else "Dark")

                toggle.on_click(flip)
                button("About", on_click=about.open).props(
                    "flat no-caps dense unelevated aria-label='About this project'"
                ).classes("linkbtn")
    ui.run_javascript(NAV_JS)
    yield

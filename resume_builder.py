"""
HackMyResume — Modular Profile Builder
Exports FRESH-format JSON compatible with hackmyresume.
Usage: python resume_builder.py [data.json]
"""
from __future__ import annotations
import json, sys, copy, subprocess, os
from pathlib import Path
from typing import Optional, Callable

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, Grid
from textual.message import Message
from textual.reactive import reactive
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import Label, Static, Input, Button, Rule, Header, Select
from textual import events

# ─── Constants ───────────────────────────────────────────────────────────────

CATEGORIES = ["experience", "education", "projects", "skills", "awards"]

DEFAULT_INFO = {
    "name":    "Lorenzo Cabrera",
    "label":   "FPGA / Hardware Engineer",
    "email":   "",
    "phone":   "",
    "website": "",
    "city":    "Buenos Aires",
    "country": "AR",
    "summary": "",
}

DEFAULT_DATA: dict = {
    "experience": [
        {"id": "exp-1", "title": "Thesis — FPGA Verification Env",
         "org": "Universidad", "dates": "2024–2025",
         "desc": "UVM testbench, agents, scoreboards, DPI-C integration"},
        {"id": "exp-2", "title": "FPGA Design Engineer (Internship)",
         "org": "[empresa]", "dates": "2023–2024",
         "desc": "RTL design in SystemVerilog, Vivado implementation flow"},
    ],
    "education": [
        {"id": "edu-1", "title": "Ingeniería Electrónica",
         "org": "[universidad]", "dates": "2020–2025",
         "desc": "Digital systems, FPGA, embedded, computer architecture"},
    ],
    "projects": [
        {"id": "proj-1", "title": "AXI-Stream Oscilloscope",
         "org": "", "dates": "2024",
         "desc": "Multi-event capture, slot-based BRAM, pre/post-trigger, SV"},
        {"id": "proj-2", "title": "Pipelined ALU / Mini CPU",
         "org": "", "dates": "2024",
         "desc": "3-state FSM, combinational ALU, synchronous RAM"},
        {"id": "proj-3", "title": "UVM Verification Environment",
         "org": "", "dates": "2025",
         "desc": "Functional coverage, scoreboards, DPI-C C++ predictor"},
        {"id": "proj-4", "title": "DC Shell Synthesis Scripts",
         "org": "", "dates": "2025",
         "desc": "TCL, SkyWater 130nm, timing + area constraints"},
    ],
    "skills": [
        {"id": "sk-1", "title": "SystemVerilog / Verilog",  "org": "", "dates": "", "desc": "RTL design, simulation, synthesis"},
        {"id": "sk-2", "title": "UVM",                       "org": "", "dates": "", "desc": "Testbench arch, agents, coverage"},
        {"id": "sk-3", "title": "Vivado / Xilinx",           "org": "", "dates": "", "desc": "FPGA impl, P&R, timing closure"},
        {"id": "sk-4", "title": "C / C++",                   "org": "", "dates": "", "desc": "DPI-C integration, algorithms"},
        {"id": "sk-5", "title": "Python",                    "org": "", "dates": "", "desc": "Automation, scripting"},
        {"id": "sk-6", "title": "TCL",                       "org": "", "dates": "", "desc": "DC Shell, Vivado batch scripting"},
        {"id": "sk-7", "title": "Design Compiler",           "org": "", "dates": "", "desc": "Logic synthesis, SkyWater 130nm"},
    ],
    "awards": [
        {"id": "aw-1", "title": "[agregar premios]", "org": "", "dates": "", "desc": ""},
    ],
}

DEFAULT_PROFILES: dict = {
    "hardware_engineer": {},
    "fpga_specialist":   {},
    "academia":          {},
}

OUTPUT_FORMATS = ["pdf", "html", "doc", "txt", "md", "json", "yml", "latex", "png", "all"]

# ─── FRESH format converter ───────────────────────────────────────────────────

def _split_dates(dates: str) -> tuple[str, str]:
    """'2022–2024' → ('2022', '2024'). Single year → (year, year)."""
    for sep in ["–", "-", "—", "/"]:
        if sep in dates:
            parts = dates.split(sep, 1)
            return parts[0].strip(), parts[1].strip()
    return dates.strip(), dates.strip()


def to_fresh(info: dict, items_by_cat: dict) -> dict:
    """Convert internal data to FRESH resume schema."""

    fresh: dict = {
        "name": info.get("name", ""),
        "info": {
            "label": info.get("label", ""),
            "brief": info.get("summary", ""),
        },
        "contact": {
            "email":   info.get("email",   ""),
            "phone":   info.get("phone",   ""),
            "website": info.get("website", ""),
        },
        "location": {
            "city":    info.get("city",    ""),
            "country": info.get("country", ""),
        },
    }

    # experience → employment.history
    exp = items_by_cat.get("experience", [])
    if exp:
        fresh["employment"] = {"history": []}
        for it in exp:
            start, end = _split_dates(it.get("dates", ""))
            fresh["employment"]["history"].append({
                "employer": it.get("org",   ""),
                "position": it.get("title", ""),
                "start":    start,
                "end":      end,
                "summary":  it.get("desc",  ""),
            })

    # education → education.history
    edu = items_by_cat.get("education", [])
    if edu:
        fresh["education"] = {"history": []}
        for it in edu:
            start, end = _split_dates(it.get("dates", ""))
            fresh["education"]["history"].append({
                "institution": it.get("org",   ""),
                "studyType":   it.get("title", ""),
                "area":        it.get("desc",  ""),
                "start":       start,
                "end":         end,
            })

    # projects
    proj = items_by_cat.get("projects", [])
    if proj:
        fresh["projects"] = []
        for it in proj:
            start, end = _split_dates(it.get("dates", ""))
            fresh["projects"].append({
                "title":       it.get("title", ""),
                "description": it.get("desc",  ""),
                "start":       start,
                "end":         end,
            })

    # skills → skills.sets
    skills = items_by_cat.get("skills", [])
    if skills:
        fresh["skills"] = {"sets": []}
        for it in skills:
            skill_list = [s.strip() for s in it.get("desc", "").split(",") if s.strip()]
            fresh["skills"]["sets"].append({
                "name":   it.get("title", ""),
                "skills": skill_list or [it.get("title", "")],
            })

    # awards
    awards = items_by_cat.get("awards", [])
    if awards:
        fresh["awards"] = []
        for it in awards:
            fresh["awards"].append({
                "title":   it.get("title",  ""),
                "date":    it.get("dates",  ""),
                "awarder": it.get("org",    ""),
                "summary": it.get("desc",   ""),
            })

    return fresh


# ─── Category Panel Widget ────────────────────────────────────────────────────

class CategoryPanel(Widget):
    can_focus = True
    cursor: reactive[int] = reactive(0)

    class Activated(Message):
        def __init__(self, category: str) -> None:
            super().__init__()
            self.category = category

    def __init__(self, category: str, get_items: Callable, is_selected: Callable, **kwargs) -> None:
        super().__init__(**kwargs)
        self.category    = category
        self.get_items   = get_items
        self.is_selected = is_selected

    def on_focus(self) -> None:
        self.post_message(self.Activated(self.category))
        self.refresh()

    def on_blur(self) -> None:
        self.refresh()

    def render(self) -> Text:
        items  = self.get_items(self.category)
        height = max(2, self.size.height - 2)
        t = Text()

        title_style = "bold underline" if self.has_focus else "bold dim"
        sel_count = sum(1 for i in items if self.is_selected(i["id"]))
        t.append(f" {self.category.upper()}", style=title_style)
        t.append(f"  {sel_count}/{len(items)}\n",
                 style="green" if sel_count else "bright_black")

        if not items:
            t.append(" (empty)\n", style="dim")
            return t

        c     = self.cursor
        start = max(0, c - height + 1) if c >= height else 0
        for idx, item in enumerate(items[start : start + height]):
            real      = start + idx
            at_cursor = self.has_focus and (real == c)
            selected  = self.is_selected(item["id"])
            box   = "▣" if selected else "▢"
            org   = f" — {item['org']}"    if item.get("org")   else ""
            dates = f" [{item['dates']}]"  if item.get("dates") else ""
            line  = f" {box}  {item['title']}{org}{dates}\n"
            if at_cursor:
                t.append(line, style="reverse")
            elif selected:
                t.append(line, style="green")
            else:
                t.append(line, style="dim")
        return t

    def on_key(self, event: events.Key) -> None:
        items = self.get_items(self.category)
        if not items:
            return
        if event.key in ("j", "down"):
            self.cursor = min(len(items) - 1, self.cursor + 1); event.stop()
        elif event.key in ("k", "up"):
            self.cursor = max(0, self.cursor - 1); event.stop()

    def focused_item(self) -> Optional[dict]:
        items = self.get_items(self.category)
        return items[self.cursor] if items and 0 <= self.cursor < len(items) else None


# ─── Modal Screens ────────────────────────────────────────────────────────────

class DetailScreen(ModalScreen):
    def __init__(self, item: dict) -> None:
        super().__init__(); self.item = item

    def compose(self) -> ComposeResult:
        it = self.item
        with Vertical(id="modal-box"):
            yield Label(f"  {it['title']}", id="modal-title")
            yield Rule()
            if it.get("org"):   yield Label(f"  org    {it['org']}",   classes="detail-row")
            if it.get("dates"): yield Label(f"  dates  {it['dates']}", classes="detail-row")
            if it.get("desc"):  yield Label(f"  desc   {it['desc']}",  classes="detail-row")
            yield Rule()
            yield Label("  [esc] close", classes="hint")

    def on_key(self, e: events.Key) -> None:
        if e.key == "escape": self.dismiss()


class AddItemScreen(ModalScreen):
    def __init__(self, category: str) -> None:
        super().__init__(); self.category = category

    def compose(self) -> ComposeResult:
        with Vertical(id="modal-box"):
            yield Label(f"  add item → [{self.category}]", id="modal-title")
            yield Rule()
            yield Input(placeholder="title *",      id="f-title")
            yield Input(placeholder="organization", id="f-org")
            yield Input(placeholder="dates (e.g. 2022–2024)", id="f-dates")
            yield Input(placeholder="description",  id="f-desc")
            yield Rule()
            with Horizontal(id="modal-btns"):
                yield Button("confirm [enter]", id="btn-ok",     variant="success")
                yield Button("cancel  [esc]",   id="btn-cancel", variant="default")

    def on_button_pressed(self, e: Button.Pressed) -> None:
        if e.button.id == "btn-ok": self._submit()
        else: self.dismiss(None)

    def on_key(self, e: events.Key) -> None:
        if e.key == "enter": self._submit()
        elif e.key == "escape": self.dismiss(None)

    def _submit(self) -> None:
        title = self.query_one("#f-title", Input).value.strip()
        if not title: return
        self.dismiss({
            "id":    f"{self.category[:3]}-{id(self)}",
            "title": title,
            "org":   self.query_one("#f-org",   Input).value.strip(),
            "dates": self.query_one("#f-dates", Input).value.strip(),
            "desc":  self.query_one("#f-desc",  Input).value.strip(),
        })


class NewProfileScreen(ModalScreen):
    def compose(self) -> ComposeResult:
        with Vertical(id="modal-box"):
            yield Label("  new profile name", id="modal-title")
            yield Rule()
            yield Input(placeholder="e.g. software_engineer", id="f-name")
            yield Rule()
            with Horizontal(id="modal-btns"):
                yield Button("create [enter]", id="btn-ok",     variant="success")
                yield Button("cancel [esc]",   id="btn-cancel", variant="default")

    def on_button_pressed(self, e: Button.Pressed) -> None:
        if e.button.id == "btn-ok": self._submit()
        else: self.dismiss(None)

    def on_key(self, e: events.Key) -> None:
        if e.key == "enter": self._submit()
        elif e.key == "escape": self.dismiss(None)

    def _submit(self) -> None:
        name = self.query_one("#f-name", Input).value.strip().lower().replace(" ", "_")
        self.dismiss(name or None)


class EditInfoScreen(ModalScreen):
    def __init__(self, info: dict) -> None:
        super().__init__(); self.info = info

    def compose(self) -> ComposeResult:
        i = self.info
        with Vertical(id="modal-box-wide"):
            yield Label("  personal info", id="modal-title")
            yield Rule()
            yield Input(value=i.get("name",""),    placeholder="full name",      id="f-name")
            yield Input(value=i.get("label",""),   placeholder="job title/label",id="f-label")
            yield Input(value=i.get("email",""),   placeholder="email",           id="f-email")
            yield Input(value=i.get("phone",""),   placeholder="phone",           id="f-phone")
            yield Input(value=i.get("website",""), placeholder="website / GitHub",id="f-website")
            yield Input(value=i.get("city",""),    placeholder="city",            id="f-city")
            yield Input(value=i.get("summary",""), placeholder="summary / objective", id="f-summary")
            yield Rule()
            with Horizontal(id="modal-btns"):
                yield Button("save [enter]", id="btn-ok",     variant="success")
                yield Button("cancel [esc]", id="btn-cancel", variant="default")

    def on_button_pressed(self, e: Button.Pressed) -> None:
        if e.button.id == "btn-ok": self._submit()
        else: self.dismiss(None)

    def on_key(self, e: events.Key) -> None:
        if e.key == "escape": self.dismiss(None)

    def _submit(self) -> None:
        self.dismiss({
            "name":    self.query_one("#f-name",    Input).value.strip(),
            "label":   self.query_one("#f-label",   Input).value.strip(),
            "email":   self.query_one("#f-email",   Input).value.strip(),
            "phone":   self.query_one("#f-phone",   Input).value.strip(),
            "website": self.query_one("#f-website", Input).value.strip(),
            "city":    self.query_one("#f-city",    Input).value.strip(),
            "country": self.info.get("country", ""),
            "summary": self.query_one("#f-summary", Input).value.strip(),
        })


class CompileScreen(ModalScreen):
    """Choose output format and run hackmyresume."""

    def __init__(self, profile_name: str, fresh_path: str) -> None:
        super().__init__()
        self.profile_name = profile_name
        self.fresh_path   = fresh_path
        self.result_text  = ""
        self.running      = False

    def compose(self) -> ComposeResult:
        with Vertical(id="modal-box-wide"):
            yield Label(f"  compile / {self.profile_name}", id="modal-title")
            yield Rule()
            yield Label("  output format:", classes="detail-row")
            yield Select(
                [(f, f) for f in OUTPUT_FORMATS],
                value="pdf",
                id="fmt-select",
            )
            yield Label("  output file (leave empty for auto):", classes="detail-row")
            yield Input(placeholder=f"out/{self.profile_name}.pdf", id="f-outfile")
            yield Rule()
            yield Static("", id="compile-status")
            yield Rule()
            with Horizontal(id="modal-btns"):
                yield Button("compile [enter]", id="btn-ok",     variant="success")
                yield Button("cancel  [esc]",   id="btn-cancel", variant="default")

    def on_button_pressed(self, e: Button.Pressed) -> None:
        if e.button.id == "btn-ok": self._run()
        else: self.dismiss(None)

    def on_key(self, e: events.Key) -> None:
        if e.key == "escape": self.dismiss(None)

    def _run(self) -> None:
        fmt     = self.query_one("#fmt-select", Select).value or "pdf"
        outfile = self.query_one("#f-outfile", Input).value.strip()
        if not outfile:
            outfile = f"out/{self.profile_name}.{fmt}"

        Path("out").mkdir(exist_ok=True)

        status = self.query_one("#compile-status", Static)
        status.update(f"[yellow]  running hackmyresume...[/]")

        cmd = ["hackmyresume", "BUILD", self.fresh_path, "TO", outfile]

        # FORCE_COLOR=0 works around the Node 18 chalk/escape-string-regexp bug
        env = {**os.environ, "FORCE_COLOR": "0", "NO_COLOR": "1"}

        try:
            proc = subprocess.run(
                cmd, capture_output=True, text=True, timeout=30, env=env
            )
            out  = (proc.stdout + proc.stderr).strip()
            if proc.returncode == 0:
                status.update(
                    f"[green]  ✓ done → {outfile}[/]\n"
                    f"[dim]  {out[:200]}[/]"
                )
            else:
                status.update(
                    f"[red]  ✗ error (code {proc.returncode})[/]\n"
                    f"[dim]{out[:400]}[/]"
                )
        except FileNotFoundError:
            status.update(
                "[red]  hackmyresume not found.[/]\n"
                "[dim]  Install with: npm install -g hackmyresume[/]"
            )
        except subprocess.TimeoutExpired:
            status.update("[red]  timeout after 30s[/]")
        except Exception as ex:
            status.update(f"[red]  error: {ex}[/]")


class ExportScreen(ModalScreen):
    def __init__(self, profile_name: str, json_text: str) -> None:
        super().__init__()
        self.profile_name = profile_name
        self.json_text    = json_text

    def compose(self) -> ComposeResult:
        with Vertical(id="export-box"):
            yield Label(f"  FRESH export / {self.profile_name}.json", id="modal-title")
            yield Rule()
            yield Static(self.json_text, id="export-content")
            yield Rule()
            yield Label("  [s] save    [esc] close", classes="hint")

    def on_key(self, e: events.Key) -> None:
        if e.key == "escape": self.dismiss(False)
        elif e.key == "s":    self.dismiss(True)


# ─── Footer ───────────────────────────────────────────────────────────────────

FOOTER_TEXT = (
    " [space] toggle  [tab] panel  [j/k] move  [v] detail  "
    "[^a/^d] sel/desel  [a] add  [i] info  [n] new profile  "
    "[[ / ]] switch profile  [e] export FRESH  [c] compile  [s] save  [q] quit"
)

# ─── Main App ─────────────────────────────────────────────────────────────────

class ResumeBuilder(App):

    CSS = """
    Screen { background: $surface; }

    #body       { height: 1fr; }
    #sidebar    { width: 24; border-right: tall $primary-darken-3; background: $surface-darken-1; }
    #main-grid  { width: 1fr; grid-size: 3 2; grid-gutter: 1 2; padding: 1; height: 1fr; }
    #footer-bar { height: 1; background: $primary-darken-3; color: $text-muted; padding: 0 1; }

    .section-label    { color: $text-muted; text-style: bold; padding: 1 1 0 1; height: 2; }
    .cat-label        { padding: 0 1; height: 1; color: $text-muted; }
    .cat-label.active { color: $success; text-style: underline bold; }
    #profile-content  { padding: 0 1; }
    #info-preview     { padding: 0 1; color: $text-muted; }
    #sidebar-spacer   { height: 1fr; }
    #summary-content  { padding: 0 1; }

    CategoryPanel        { border: round $primary-darken-3; height: 1fr; }
    CategoryPanel:focus  { border: round $accent; }
    #panel-empty { height: 1fr; }

    DetailScreen, AddItemScreen, NewProfileScreen,
    EditInfoScreen, CompileScreen { align: center middle; }
    ExportScreen { align: center middle; }

    #modal-box      { width: 62; background: $surface-darken-1; border: tall $primary; padding: 1; }
    #modal-box-wide { width: 72; background: $surface-darken-1; border: tall $primary; padding: 1; }
    #export-box     { width: 86; height: 80%; background: $surface-darken-1; border: tall $accent; padding: 1; }
    #export-content { color: $success; height: 1fr; overflow-y: auto; }
    #compile-status { padding: 0 0; min-height: 3; }
    #modal-title    { color: $accent; text-style: bold; }
    .detail-row     { color: $text-muted; }
    .hint           { color: $text-disabled; }
    #modal-btns     { height: 3; align: center middle; }
    #modal-btns Button { margin: 0 1; }
    Input  { margin: 0 0 1 0; }
    Select { margin: 0 0 1 0; }
    Rule   { color: $primary-darken-3; margin: 0; }
    """

    BINDINGS = [
        Binding("space",     "toggle_item",  "", show=False),
        Binding("tab",       "next_panel",   "", show=False),
        Binding("shift+tab", "prev_panel",   "", show=False),
        Binding("v",         "view_detail",  "", show=False),
        Binding("ctrl+a",    "select_all",   "", show=False),
        Binding("ctrl+d",    "deselect_all", "", show=False),
        Binding("a",         "add_item",     "", show=False),
        Binding("i",         "edit_info",    "", show=False),
        Binding("n",         "new_profile",  "", show=False),
        Binding("d",         "del_profile",  "", show=False),
        Binding("e",         "export",       "", show=False),
        Binding("c",         "compile",      "", show=False),
        Binding("s",         "save_data",    "", show=False),
        Binding("[",         "prev_profile", "", show=False),
        Binding("]",         "next_profile", "", show=False),
        Binding("q",         "quit",         "", show=False),
    ]

    active_category: reactive[str] = reactive(CATEGORIES[0])
    active_profile:  reactive[str] = reactive("hardware_engineer")

    def __init__(self, data_path: Optional[Path] = None) -> None:
        super().__init__()
        self.data_path = data_path
        if data_path and data_path.exists():
            saved         = json.loads(data_path.read_text())
            self.data     = saved.get("data",     copy.deepcopy(DEFAULT_DATA))
            self.profiles = saved.get("profiles", copy.deepcopy(DEFAULT_PROFILES))
            self.info     = saved.get("info",     copy.deepcopy(DEFAULT_INFO))
        else:
            self.data     = copy.deepcopy(DEFAULT_DATA)
            self.profiles = copy.deepcopy(DEFAULT_PROFILES)
            self.info     = copy.deepcopy(DEFAULT_INFO)
        if self.active_profile not in self.profiles:
            self.active_profile = next(iter(self.profiles))

    # ── helpers ───────────────────────────────────────────────────────────────

    def _is_sel(self, item_id: str) -> bool:
        return bool(self.profiles.get(self.active_profile, {}).get(item_id))

    def _toggle(self, item_id: str) -> None:
        p = self.profiles.setdefault(self.active_profile, {})
        p[item_id] = not p.get(item_id, False)

    def _active_panel(self) -> Optional[CategoryPanel]:
        try:   return self.query_one(f"#panel-{self.active_category}", CategoryPanel)
        except: return None

    def _refresh_panels(self) -> None:
        for cat in CATEGORIES:
            try: self.query_one(f"#panel-{cat}", CategoryPanel).refresh()
            except: pass

    def _refresh_sidebar(self) -> None:
        for cat in CATEGORIES:
            lbl = self.query_one(f"#cat-lbl-{cat}", Label)
            if cat == self.active_category: lbl.add_class("active")
            else:                           lbl.remove_class("active")

        lines = []
        for p in self.profiles:
            marker = "▶" if p == self.active_profile else " "
            color  = "yellow" if p == self.active_profile else "bright_black"
            lines.append(f"[{color}]{marker} {p}[/]")
        self.query_one("#profile-content", Static).update("\n".join(lines))

        name  = self.info.get("name",  "—")
        label = self.info.get("label", "")
        self.query_one("#info-preview", Static).update(
            f"[dim]{name}[/]\n[bright_black]{label}[/]"
        )

        slines = []
        for cat in CATEGORIES:
            total = len(self.data.get(cat, []))
            sel   = sum(1 for i in self.data.get(cat, []) if self._is_sel(i["id"]))
            color = "green" if sel else "bright_black"
            slines.append(f"[dim]{cat:<12}[/][{color}]{sel}/{total}[/]")
        self.query_one("#summary-content", Static).update("\n".join(slines))

        self.sub_title = f"profile: {self.active_profile}"

    def _build_fresh_for_profile(self) -> dict:
        sel_ids = {k for k, v in self.profiles.get(self.active_profile, {}).items() if v}
        items_by_cat: dict = {}
        for cat in CATEGORIES:
            items_by_cat[cat] = [i for i in self.data.get(cat, []) if i["id"] in sel_ids]
        return to_fresh(self.info, items_by_cat)

    # ── compose ───────────────────────────────────────────────────────────────

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="body"):
            with Vertical(id="sidebar"):
                yield Label("  INFO", classes="section-label")
                yield Static("", id="info-preview")
                yield Rule()
                yield Label("  CATEGORIES", classes="section-label")
                for cat in CATEGORIES:
                    yield Label(
                        f"  {cat}", id=f"cat-lbl-{cat}",
                        classes="cat-label" + (" active" if cat == self.active_category else ""),
                    )
                yield Rule()
                yield Label("  PROFILES", classes="section-label")
                yield Static("", id="profile-content")
                yield Static("", id="sidebar-spacer")
                yield Rule()
                yield Label("  SUMMARY", classes="section-label")
                yield Static("", id="summary-content")
            with Grid(id="main-grid"):
                for cat in CATEGORIES:
                    yield CategoryPanel(
                        cat,
                        get_items   = lambda c, d=self.data: d.get(c, []),
                        is_selected = self._is_sel,
                        id          = f"panel-{cat}",
                    )
                yield Static("", id="panel-empty")
        yield Static(FOOTER_TEXT, id="footer-bar")

    def on_mount(self) -> None:
        self.title = "HackMyResume — Modular Profile Builder"
        self._refresh_sidebar()
        self.query_one(f"#panel-{self.active_category}").focus()

    def on_category_panel_activated(self, msg: CategoryPanel.Activated) -> None:
        self.active_category = msg.category
        self._refresh_sidebar()

    # ── actions ───────────────────────────────────────────────────────────────

    def action_next_panel(self) -> None:
        idx = CATEGORIES.index(self.active_category)
        self.query_one(f"#panel-{CATEGORIES[(idx+1) % len(CATEGORIES)]}").focus()

    def action_prev_panel(self) -> None:
        idx = CATEGORIES.index(self.active_category)
        self.query_one(f"#panel-{CATEGORIES[(idx-1) % len(CATEGORIES)]}").focus()

    def action_toggle_item(self) -> None:
        panel = self._active_panel()
        if panel:
            item = panel.focused_item()
            if item:
                self._toggle(item["id"])
                self._refresh_panels()
                self._refresh_sidebar()

    def action_view_detail(self) -> None:
        panel = self._active_panel()
        if panel:
            item = panel.focused_item()
            if item: self.push_screen(DetailScreen(item))

    def action_select_all(self) -> None:
        p = self.profiles.setdefault(self.active_profile, {})
        for item in self.data.get(self.active_category, []):
            p[item["id"]] = True
        self._refresh_panels(); self._refresh_sidebar()

    def action_deselect_all(self) -> None:
        p = self.profiles.setdefault(self.active_profile, {})
        for item in self.data.get(self.active_category, []):
            p[item["id"]] = False
        self._refresh_panels(); self._refresh_sidebar()

    def action_add_item(self) -> None:
        def handle(result):
            if result:
                self.data.setdefault(self.active_category, []).append(result)
                self._refresh_panels(); self._refresh_sidebar()
        self.push_screen(AddItemScreen(self.active_category), handle)

    def action_edit_info(self) -> None:
        def handle(result):
            if result:
                self.info = result
                self._refresh_sidebar()
        self.push_screen(EditInfoScreen(self.info), handle)

    def action_new_profile(self) -> None:
        def handle(name):
            if name and name not in self.profiles:
                self.profiles[name] = {}
                self.active_profile = name
                self._refresh_panels(); self._refresh_sidebar()
        self.push_screen(NewProfileScreen(), handle)

    def action_del_profile(self) -> None:
        if len(self.profiles) <= 1:
            self.notify("Cannot delete the last profile.", severity="warning"); return
        del self.profiles[self.active_profile]
        self.active_profile = next(iter(self.profiles))
        self._refresh_panels(); self._refresh_sidebar()
        self.notify("Profile deleted.")

    def action_prev_profile(self) -> None:
        keys = list(self.profiles.keys())
        self.active_profile = keys[(keys.index(self.active_profile) - 1) % len(keys)]
        self._refresh_panels(); self._refresh_sidebar()

    def action_next_profile(self) -> None:
        keys = list(self.profiles.keys())
        self.active_profile = keys[(keys.index(self.active_profile) + 1) % len(keys)]
        self._refresh_panels(); self._refresh_sidebar()

    def action_export(self) -> None:
        fresh     = self._build_fresh_for_profile()
        json_text = json.dumps(fresh, indent=2, ensure_ascii=False)

        def handle(save: bool):
            if save:
                fname = f"{self.active_profile}.fresh.json"
                Path(fname).write_text(json_text, encoding="utf-8")
                self.notify(f"FRESH JSON saved → {fname}", severity="information")
        self.push_screen(ExportScreen(self.active_profile, json_text), handle)

    def action_compile(self) -> None:
        """Save FRESH JSON then open compile dialog."""
        fresh = self._build_fresh_for_profile()
        Path("out").mkdir(exist_ok=True)
        fresh_path = f"out/{self.active_profile}.fresh.json"
        Path(fresh_path).write_text(
            json.dumps(fresh, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        self.notify(f"FRESH JSON written → {fresh_path}", severity="information")
        self.push_screen(CompileScreen(self.active_profile, fresh_path))

    def action_save_data(self) -> None:
        path = self.data_path or Path("resume_data.json")
        path.write_text(
            json.dumps(
                {"info": self.info, "data": self.data, "profiles": self.profiles},
                indent=2, ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        self.notify(f"Saved → {path}", severity="information")


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    ResumeBuilder(data_path=path).run()

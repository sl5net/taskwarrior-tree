"""Modal screen for choosing or creating a target group."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.events import Key
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, OptionList
from textual.widgets.option_list import Option


class GroupChooseModal(ModalScreen[str | None]):
    CSS = """
    GroupChooseModal {
        align: center middle;
    }
    #gcbox {
        width: 68;
        max-width: 92%;
        height: auto;
        max-height: 80%;
        border: thick $accent;
        background: $surface;
        padding: 1 2;
    }
    #gc_hint {
        color: $text-muted;
        margin-bottom: 1;
    }
    #gc_list {
        height: auto;
        max-height: 14;
        margin-top: 1;
        border: round $panel;
    }
    #gcbuttons {
        margin-top: 1;
        height: auto;
        align: right middle;
    }
    #gcbuttons Button {
        margin-left: 1;
    }
    """

    BINDINGS = [Binding("escape", "cancel", "Abbrechen")]

    def __init__(
        self,
        title: str,
        groups: list[str],
        current_group: str = "",
        initial_text: str = "",
        allow_root: bool = True,
    ) -> None:
        super().__init__()
        self.prompt_title = title
        self.groups = sorted(set(g for g in groups if g))
        self.current_group = current_group
        self.initial_text = initial_text
        self.allow_root = allow_root
        self._option_values: list[str] = []
        self._done = False

    def compose(self) -> ComposeResult:
        with Vertical(id="gcbox"):
            yield Label(f"[bold]{self.prompt_title}[/bold]")
            yield Label("Tippen zum Filtern / Neu anlegen · ↑/↓ wählen · Enter übernehmen", id="gc_hint")
            yield Input(value=self.initial_text, placeholder="Gruppenname z. B. Ideen.App", id="gc_input")
            yield OptionList(id="gc_list")
            with Horizontal(id="gcbuttons"):
                yield Button("Abbrechen (Esc)", id="cancel")
                yield Button("Übernehmen (Enter)", variant="primary", id="ok")

    def on_mount(self) -> None:
        self._rebuild_options(self.initial_text)
        inp = self.query_one("#gc_input", Input)
        inp.focus()
        inp.cursor_position = len(inp.value)

    def _rebuild_options(self, query: str) -> None:
        ol = self.query_one("#gc_list", OptionList)
        ol.clear_options()
        self._option_values = []

        q = query.strip()
        q_low = q.lower()

        # Passende vorhandene Gruppen zuerst sammeln (Untergruppen nach oben)
        matched = [g for g in self.groups if q_low in g.lower()]
        if self.current_group:
            prefix = self.current_group + "."
            matched.sort(key=lambda g: (0 if g.startswith(prefix) else 1, g.lower()))

        if q and q not in self.groups:
            ol.add_option(Option(f"➕ Neue Gruppe anlegen: {q}"))
            self._option_values.append(q)

        for g in matched:
            marker = "  (aktuell)" if g == self.current_group else ""
            ol.add_option(Option(f"📁 {g}{marker}"))
            self._option_values.append(g)

        if self.allow_root and self.current_group and (not q or "ohne".startswith(q_low)):
            ol.add_option(Option("⬆ (Ohne Gruppe / oberste Ebene)"))
            self._option_values.append("")

        if self._option_values:
            ol.highlighted = 0

    def on_input_changed(self, event: Input.Changed) -> None:
        self._rebuild_options(event.value)

    def on_key(self, event: Key) -> None:
        ol = self.query_one("#gc_list", OptionList)
        if event.key == "down":
            if self._option_values:
                cur = 0 if ol.highlighted is None else ol.highlighted
                ol.highlighted = min(len(self._option_values) - 1, cur + 1)
            event.stop()
            event.prevent_default()
        elif event.key == "up":
            if self._option_values:
                cur = 0 if ol.highlighted is None else ol.highlighted
                ol.highlighted = max(0, cur - 1)
            event.stop()
            event.prevent_default()

    def _finish(self, value: str | None) -> None:
        if self._done:
            return
        self._done = True
        self.dismiss(value)

    def _submit_selected(self) -> None:
        ol = self.query_one("#gc_list", OptionList)
        if self._option_values and ol.highlighted is not None and 0 <= ol.highlighted < len(self._option_values):
            self._finish(self._option_values[ol.highlighted])
        else:
            self._finish(self.query_one("#gc_input", Input).value.strip())

    def action_cancel(self) -> None:
        self._finish(None)

    def on_input_submitted(self, _: Input.Submitted) -> None:
        self._submit_selected()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        idx = event.option_index
        if 0 <= idx < len(self._option_values):
            self._finish(self._option_values[idx])

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ok":
            self._submit_selected()
        else:
            self.action_cancel()

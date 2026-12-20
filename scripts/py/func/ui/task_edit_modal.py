"""Modal screen for creating and editing a task."""

from __future__ import annotations

from typing import Any

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Select


class TaskEditModal(ModalScreen[dict[str, Any] | None]):
    CSS = """
    TaskEditModal {
        align: center middle;
    }
    #dialog {
        width: 72;
        max-width: 92%;
        height: auto;
        border: thick $accent;
        background: $surface;
        padding: 1 2;
    }
    .field-label {
        margin-top: 1;
        color: $text-muted;
    }
    #buttons {
        margin-top: 2;
        height: auto;
        align: right middle;
    }
    #buttons Button {
        margin-left: 1;
    }
    """

    BINDINGS = [
        Binding("escape", "cancel", "Abbrechen"),
        Binding("ctrl+s", "save", "Speichern"),
    ]

    def __init__(
        self,
        title: str,
        description: str = "",
        project: str = "",
        priority: str = "",
        tags: list[str] | None = None,
    ) -> None:
        super().__init__()
        self.modal_title = title
        self.init_desc = description
        self.init_proj = project
        self.init_prio = priority if priority in ("H", "M", "L") else ""
        self.init_tags = " ".join(tags or [])

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Label(f"[bold]{self.modal_title}[/bold]")
            yield Label("Beschreibung (Enter = Speichern, Esc = Abbrechen)", classes="field-label")
            yield Input(value=self.init_desc, placeholder="Aufgabe...", id="desc")
            yield Label("Gruppe / Projekt (z. B. Ideen.App.Login)", classes="field-label")
            yield Input(value=self.init_proj, placeholder="(leer = ohne Gruppe)", id="proj")
            yield Label("Priorität", classes="field-label")
            yield Select(
                options=[
                    ("Keine", ""),
                    ("Hoch (H)", "H"),
                    ("Mittel (M)", "M"),
                    ("Niedrig (L)", "L"),
                ],
                value=self.init_prio,
                allow_blank=False,
                id="prio",
            )
            yield Label("Tags (mit Leerzeichen getrennt, z. B. idee wichtig)", classes="field-label")
            yield Input(value=self.init_tags, placeholder="optional", id="tags")
            with Horizontal(id="buttons"):
                yield Button("Abbrechen (Esc)", id="cancel")
                yield Button("Speichern (Enter)", variant="primary", id="save")

    def on_mount(self) -> None:
        self.query_one("#desc", Input).focus()

    def action_cancel(self) -> None:
        self.dismiss(None)

    def action_save(self) -> None:
        desc = self.query_one("#desc", Input).value.strip()
        if not desc:
            self.notify("Beschreibung darf nicht leer sein.", severity="warning")
            self.query_one("#desc", Input).focus()
            return
        proj = self.query_one("#proj", Input).value.strip()
        prio_val = self.query_one("#prio", Select).value
        prio = str(prio_val) if prio_val in ("H", "M", "L") else ""
        raw_tags = self.query_one("#tags", Input).value.strip().split()
        tags = [t.lstrip("+") for t in raw_tags if t.lstrip("+")]
        self.dismiss(
            {
                "description": desc,
                "project": proj,
                "priority": prio,
                "tags": tags,
            }
        )

    def on_input_submitted(self, _: Input.Submitted) -> None:
        self.action_save()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "save":
            self.action_save()
        else:
            self.action_cancel()

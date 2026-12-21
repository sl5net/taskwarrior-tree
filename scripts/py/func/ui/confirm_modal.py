"""Modal confirmation dialog."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Label


class ConfirmModal(ModalScreen[bool]):
    CSS = """
    ConfirmModal {
        align: center middle;
    }
    #cbox {
        width: 60;
        max-width: 90%;
        height: auto;
        border: thick $warning;
        background: $surface;
        padding: 1 2;
    }
    #cbuttons {
        margin-top: 1;
        height: auto;
        align: right middle;
    }
    #cbuttons Button {
        margin-left: 1;
    }
    """

    BINDINGS = [
        Binding("escape", "no", "Nein"),
        Binding("n", "no", "Nein"),
        Binding("y", "yes", "Ja"),
        Binding("j", "yes", "Ja"),
        Binding("enter", "yes", "Ja"),
    ]

    def __init__(self, message: str) -> None:
        super().__init__()
        self.message = message

    def compose(self) -> ComposeResult:
        with Vertical(id="cbox"):
            yield Label(self.message)
            with Horizontal(id="cbuttons"):
                yield Button("Nein (Esc)", id="no")
                yield Button("Ja (Enter)", variant="warning", id="yes")


    def on_mount(self) -> None:
        # Focus the confirm button so Enter confirms by default instead of
        # activating the first-composed cancel button (which dismisses False).
        self.query_one("#yes", Button).focus()

    def action_no(self) -> None:
        self.dismiss(False)

    def action_yes(self) -> None:
        self.dismiss(True)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "yes")

"""Tree widget with keyboard navigation bindings."""

from __future__ import annotations

from textual.binding import Binding
from textual.widgets import Tree

from scripts.py.func.node_meta import NodeMeta


class TaskTree(Tree[NodeMeta]):
    auto_expand = False

    BINDINGS = [
        Binding("up", "cursor_up", "Hoch", show=False),
        Binding("down", "cursor_down", "Runter", show=False),
        Binding("k", "cursor_up", "Hoch", show=False),
        Binding("j", "cursor_down", "Runter", show=False),
        Binding("pageup", "page_up_cursor", "Seite ↑", show=False),
        Binding("pagedown", "page_down_cursor", "Seite ↓", show=False),
        Binding("left", "collapse_or_parent", "Zuklappen"),
        Binding("right", "expand_or_child", "Aufklappen"),
        Binding("space", "app.toggle_done", "Abhaken", priority=True),
        Binding("enter", "app.edit_item", "Editieren", priority=True),
        Binding("tab", "app.indent_item", "Gruppieren", priority=True),
        Binding("shift+tab", "app.outdent_item", "Rausgruppieren", priority=True),
        Binding("ctrl+up", "app.move_up", "Task ↑", priority=True),
        Binding("ctrl+down", "app.move_down", "Task ↓", priority=True),
        Binding("K", "app.move_up", "Task ↑", show=False),
        Binding("J", "app.move_down", "Task ↓", show=False),
        Binding("ctrl+right", "app.nest_under_previous", "Verschachteln", priority=True),
        Binding("ctrl+left", "app.unnest_task", "Entschachteln", priority=True),
    ]

    def action_page_up_cursor(self) -> None:
        steps = max(1, self.size.height - 2)
        for _ in range(steps):
            self.action_cursor_up()

    def action_page_down_cursor(self) -> None:
        steps = max(1, self.size.height - 2)
        for _ in range(steps):
            self.action_cursor_down()

    def action_collapse_or_parent(self) -> None:
        node = self.cursor_node
        if node is None:
            return
        if node.allow_expand and node.is_expanded:
            node.collapse()
        elif node.parent is not None and node.parent is not self.root:
            self.move_cursor(node.parent)

    def action_expand_or_child(self) -> None:
        node = self.cursor_node
        if node is None:
            return
        if node.allow_expand:
            if not node.is_expanded:
                node.expand()
            elif node.children:
                self.move_cursor(node.children[0])

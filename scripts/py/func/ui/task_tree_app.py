"""Main Textual application for TaskTree."""

from __future__ import annotations

from typing import Any

from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import Footer, Header, Static
from textual.widgets.tree import TreeNode

from scripts.py.func.config import PRIO_ORDER
from scripts.py.func.node_meta import NodeMeta
from scripts.py.func.order.load_order_map import load_order_map
from scripts.py.func.order.save_order_map import save_order_map
from scripts.py.func.taskwarrior.load_tasks import load_tasks
from scripts.py.func.taskwarrior.run_task import run_task
from scripts.py.func.ui.confirm_modal import ConfirmModal
from scripts.py.func.ui.group_choose_modal import GroupChooseModal
from scripts.py.func.ui.task_edit_modal import TaskEditModal
from scripts.py.func.ui.task_tree import TaskTree


class TaskTreeApp(App[None]):
    TITLE = "TaskTree (Taskwarrior)"
    CSS = """
    TaskTree {
        height: 1fr;
        padding: 0 1;
    }
    #statusbar {
        height: 1;
        background: $panel;
        color: $text-muted;
        padding: 0 1;
    }
    """

    BINDINGS = [
        Binding("a", "add_item", "Neu"),
        Binding("e", "edit_item", "Edit", show=False),
        Binding("d", "toggle_done", "Abhaken", show=False),
        Binding("x", "delete_item", "Löschen"),
        Binding("s", "reset_sort", "Prio-Sort"),
        Binding("v", "toggle_completed", "Erledigte"),
        Binding("c", "toggle_all_expand", "Alle auf/zu"),
        Binding("r", "refresh_tree", "Laden"),
        Binding("q", "quit", "Beenden"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.tasks: list[dict[str, Any]] = []
        self.all_projects: list[str] = []
        self.order_map: dict[str, list[str]] = load_order_map()
        self.show_completed: bool = True
        self.all_expanded: bool = True

    def compose(self) -> ComposeResult:
        yield Header()
        yield TaskTree("Aufgaben", data=NodeMeta(kind="root"))
        yield Static("", id="statusbar")
        yield Footer()

    def on_mount(self) -> None:
        tree = self.query_one(TaskTree)
        tree.show_root = False
        tree.focus()
        self.refresh_tree(initial=True)

    def _collect_expanded_projects(self, node: TreeNode[NodeMeta], out: set[str]) -> None:
        for child in node.children:
            if child.data and child.data.kind == "project":
                if child.is_expanded:
                    out.add(child.data.project)
                self._collect_expanded_projects(child, out)

    def _find_node_by_key(
        self, node: TreeNode[NodeMeta], target_uuid: str | None, target_project: str | None
    ) -> TreeNode[NodeMeta] | None:
        for child in node.children:
            if child.data:
                if target_uuid and child.data.kind == "task" and child.data.uuid == target_uuid:
                    return child
                if not target_uuid and target_project and child.data.kind == "project" and child.data.project == target_project:
                    return child
            found = self._find_node_by_key(child, target_uuid, target_project)
            if found is not None:
                return found
        return None

    def _format_project_label(self, name: str, done: int, total: int) -> Text:
        pct = round(done * 100 / total) if total > 0 else 0
        txt = Text()
        txt.append("📁 ", style="bold cyan")
        txt.append(name, style="bold white")
        if total > 0:
            color = "bold green" if done == total else ("yellow" if pct >= 50 else "cyan")
            txt.append(f"  [{done}/{total} · {pct}%]", style=color)
        return txt

    def _format_task_label(self, t: dict[str, Any]) -> Text:
        is_done = t.get("status") == "completed"
        prio = t.get("priority", "")
        desc = t.get("description", "")
        tags = t.get("tags") or []

        txt = Text()
        if is_done:
            txt.append("[x] ", style="dim green")
        else:
            txt.append("[ ] ", style="bold white")

        if prio == "H":
            txt.append("[H] ", style="bold red" if not is_done else "dim")
        elif prio == "M":
            txt.append("[M] ", style="bold yellow" if not is_done else "dim")
        elif prio == "L":
            txt.append("[L] ", style="blue" if not is_done else "dim")

        if is_done:
            txt.append(desc, style="dim strike")
        else:
            txt.append(desc, style="white")

        if tags:
            txt.append("  " + " ".join(f"+{tag}" for tag in tags), style="dim magenta")
        return txt

    def _sort_project_tasks(self, proj_path: str, proj_tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        manual_list = self.order_map.get(proj_path, [])
        manual_idx = {uuid: i for i, uuid in enumerate(manual_list)}

        def key(t: dict[str, Any]) -> tuple[int, int, int, float, str]:
            is_done = 1 if t.get("status") == "completed" else 0
            uuid = str(t.get("uuid") or "")
            m_pos = manual_idx.get(uuid, 10**9) if is_done == 0 else 10**9
            prio = PRIO_ORDER.get(t.get("priority", ""), 3)
            urg = -float(t.get("urgency") or 0.0)
            return (is_done, m_pos, prio, urg, str(t.get("description", "")).lower())

        return sorted(proj_tasks, key=key)

    def refresh_tree(
        self,
        initial: bool = False,
        focus_uuid: str | None = None,
        focus_project: str | None = None,
    ) -> None:
        tree = self.query_one(TaskTree)

        expanded_projects: set[str] = set()
        if not initial:
            self._collect_expanded_projects(tree.root, expanded_projects)

        if focus_uuid is None and focus_project is None and tree.cursor_node and tree.cursor_node.data:
            if tree.cursor_node.data.kind == "task":
                focus_uuid = tree.cursor_node.data.uuid
            elif tree.cursor_node.data.kind == "project":
                focus_project = tree.cursor_node.data.project

        tasks, err = load_tasks()
        if err:
            self.notify(err, severity="error")
            return
        self.tasks = tasks

        all_projects_set: set[str] = set()
        tasks_by_proj: dict[str, list[dict[str, Any]]] = {}
        for t in tasks:
            proj = (t.get("project") or "").strip()
            tasks_by_proj.setdefault(proj, []).append(t)
            if proj:
                parts = proj.split(".")
                for i in range(1, len(parts) + 1):
                    all_projects_set.add(".".join(parts[:i]))

        self.all_projects = sorted(all_projects_set)

        stats: dict[str, list[int]] = {p: [0, 0] for p in all_projects_set}
        total_done = 0
        total_all = 0
        for t in tasks:
            done_inc = 1 if t.get("status") == "completed" else 0
            total_done += done_inc
            total_all += 1
            proj = (t.get("project") or "").strip()
            if proj:
                parts = proj.split(".")
                for i in range(1, len(parts) + 1):
                    prefix = ".".join(parts[:i])
                    stats[prefix][0] += done_inc
                    stats[prefix][1] += 1

        tree.clear()
        tree.root.expand()

        children_map: dict[str, list[str]] = {}
        for p in self.all_projects:
            parent_p = p.rsplit(".", 1)[0] if "." in p else ""
            children_map.setdefault(parent_p, []).append(p)

        def populate(parent_node: TreeNode[NodeMeta], proj_path: str) -> None:
            for sub_p in children_map.get(proj_path, []):
                short_name = sub_p.rsplit(".", 1)[-1]
                done_c, tot_c = stats.get(sub_p, [0, 0])
                sub_node = parent_node.add(
                    self._format_project_label(short_name, done_c, tot_c),
                    data=NodeMeta(kind="project", project=sub_p),
                    expand=initial or (sub_p in expanded_projects),
                )
                populate(sub_node, sub_p)

            proj_tasks = self._sort_project_tasks(proj_path, tasks_by_proj.get(proj_path, []))
            for t in proj_tasks:
                if not self.show_completed and t.get("status") == "completed":
                    continue
                parent_node.add_leaf(
                    self._format_task_label(t),
                    data=NodeMeta(
                        kind="task",
                        project=proj_path,
                        uuid=t.get("uuid"),
                        task=t,
                    ),
                )

        populate(tree.root, "")

        pct_all = round(total_done * 100 / total_all) if total_all > 0 else 0
        vis = "An" if self.show_completed else "Aus"
        self.query_one("#statusbar", Static).update(
            f"Gesamt: {total_done}/{total_all} ({pct_all}%)  |  Strg+↑/↓ (oder Shift+K/J): schieben  |  s: Prio-Sort  |  Erledigte (v): {vis}"
        )

        target = self._find_node_by_key(tree.root, focus_uuid, focus_project)
        focus_node = target if target is not None else (tree.root.children[0] if tree.root.children else None)
        if focus_node is not None:
            tree.call_after_refresh(self._restore_tree_cursor, tree, focus_node)

    def _restore_tree_cursor(self, tree: TaskTree, node: TreeNode[NodeMeta]) -> None:
        """Apply cursor and scroll position after Textual rebuilds tree lines."""
        if node.parent is not None or node is tree.root:
            tree.move_cursor(node)
            tree.scroll_to_node(node)

    def action_refresh_tree(self) -> None:
        self.refresh_tree()

    def action_toggle_completed(self) -> None:
        self.show_completed = not self.show_completed
        self.refresh_tree()

    def action_toggle_all_expand(self) -> None:
        tree = self.query_one(TaskTree)
        self.all_expanded = not self.all_expanded
        for child in tree.root.children:
            if child.allow_expand:
                if self.all_expanded:
                    child.expand_all()
                else:
                    child.collapse_all()

    def _current_meta(self) -> tuple[TreeNode[NodeMeta] | None, NodeMeta | None]:
        tree = self.query_one(TaskTree)
        node = tree.cursor_node
        return node, (node.data if node else None)

    def _tasks_under_project(self, proj_prefix: str) -> list[dict[str, Any]]:
        return [
            t
            for t in self.tasks
            if (t.get("project") or "") == proj_prefix
            or (t.get("project") or "").startswith(proj_prefix + ".")
        ]

    def _move_task(self, direction: int) -> None:
        _, meta = self._current_meta()
        if not meta or meta.kind != "task" or not meta.uuid or not meta.task:
            self.notify("Bitte eine einzelne Aufgabe markieren zum Verschieben.")
            return
        if meta.task.get("status") == "completed":
            self.notify("Nur offene Aufgaben können verschoben werden.")
            return

        proj = meta.project
        proj_tasks = [
            t
            for t in self.tasks
            if (t.get("project") or "").strip() == proj and t.get("status") != "completed"
        ]
        ordered = self._sort_project_tasks(proj, proj_tasks)
        uuids = [str(t["uuid"]) for t in ordered if t.get("uuid")]
        if meta.uuid not in uuids:
            return
        idx = uuids.index(meta.uuid)
        new_idx = idx + direction
        if new_idx < 0 or new_idx >= len(uuids):
            return

        uuids[idx], uuids[new_idx] = uuids[new_idx], uuids[idx]
        self.order_map[proj] = uuids
        save_order_map(self.order_map)
        self.refresh_tree(focus_uuid=meta.uuid)

    def action_move_up(self) -> None:
        self._move_task(-1)

    def action_move_down(self) -> None:
        self._move_task(1)

    def action_reset_sort(self) -> None:
        _, meta = self._current_meta()
        if not meta:
            return
        proj = meta.project
        if proj in self.order_map:
            del self.order_map[proj]
            save_order_map(self.order_map)
            self.notify(f"Gruppe '{proj or 'Oberste Ebene'}' wieder nach Priorität sortiert.")
            self.refresh_tree(
                focus_uuid=meta.uuid if meta.kind == "task" else None,
                focus_project=meta.project if meta.kind == "project" else None,
            )
        else:
            self.notify("Diese Gruppe ist bereits nach Priorität sortiert.")

    def action_toggle_done(self) -> None:
        _, meta = self._current_meta()
        if not meta:
            return

        if meta.kind == "task" and meta.task and meta.uuid:
            is_done = meta.task.get("status") == "completed"
            if is_done:
                ok, err = run_task([meta.uuid, "modify", "status:pending"])
            else:
                ok, err = run_task([meta.uuid, "done"])
            if not ok:
                self.notify(err, severity="error")
            else:
                self.refresh_tree(focus_uuid=meta.uuid)
            return

        if meta.kind == "project":
            sub_tasks = self._tasks_under_project(meta.project)
            open_uuids = [
                t["uuid"] for t in sub_tasks if t.get("status") != "completed" and t.get("uuid")
            ]
            if open_uuids:
                def on_confirm(confirmed: bool | None) -> None:
                    if not confirmed:
                        return
                    ok, err = run_task([*open_uuids, "done"])
                    if not ok:
                        self.notify(err, severity="error")
                    else:
                        self.refresh_tree(focus_project=meta.project)

                self.push_screen(
                    ConfirmModal(
                        f"Alle [bold]{len(open_uuids)}[/bold] offenen Aufgaben in "
                        f"[cyan]{meta.project}[/cyan] als erledigt abhaken?"
                    ),
                    on_confirm,
                )
            else:
                done_uuids = [
                    t["uuid"] for t in sub_tasks if t.get("status") == "completed" and t.get("uuid")
                ]
                if not done_uuids:
                    return

                def on_reopen(confirmed: bool | None) -> None:
                    if not confirmed:
                        return
                    ok, err = run_task([*done_uuids, "modify", "status:pending"])
                    if not ok:
                        self.notify(err, severity="error")
                    else:
                        self.refresh_tree(focus_project=meta.project)

                self.push_screen(
                    ConfirmModal(
                        f"Alle [bold]{len(done_uuids)}[/bold] Aufgaben in "
                        f"[cyan]{meta.project}[/cyan] wieder öffnen?"
                    ),
                    on_reopen,
                )

    def action_add_item(self) -> None:
        _, meta = self._current_meta()
        default_proj = meta.project if meta else ""

        def on_save(res: dict[str, Any] | None) -> None:
            if not res:
                return
            args = ["add"]
            if res["project"]:
                args.append(f"project:{res['project']}")
            if res["priority"]:
                args.append(f"priority:{res['priority']}")
            for tag in res["tags"]:
                args.append(f"+{tag}")
            args.extend(["--", res["description"]])
            ok, err = run_task(args)
            if not ok:
                self.notify(err, severity="error")
            else:
                self.refresh_tree(focus_project=res["project"] or None)

        self.push_screen(TaskEditModal("Neue Aufgabe", project=default_proj), on_save)

    def action_edit_item(self) -> None:
        _, meta = self._current_meta()
        if not meta:
            return

        if meta.kind == "project":
            old_proj = meta.project

            def on_rename(new_proj: str | None) -> None:
                if new_proj is None or new_proj == old_proj:
                    return
                self._rename_project_prefix(old_proj, new_proj)

            self.push_screen(
                GroupChooseModal(
                    f"Gruppe '{old_proj}' umbenennen / verschieben:",
                    groups=self.all_projects,
                    current_group=old_proj,
                    initial_text=old_proj,
                ),
                on_rename,
            )
            return

        if meta.kind == "task" and meta.task and meta.uuid:
            t = meta.task
            old_tags = set(t.get("tags") or [])

            def on_save(res: dict[str, Any] | None) -> None:
                if not res:
                    return
                new_tags = set(res["tags"])
                args = [meta.uuid, "modify", f"project:{res['project']}", f"priority:{res['priority']}"]
                for tag in sorted(new_tags - old_tags):
                    args.append(f"+{tag}")
                for tag in sorted(old_tags - new_tags):
                    args.append(f"-{tag}")
                args.extend(["--", res["description"]])
                ok, err = run_task(args)
                if not ok:
                    self.notify(err, severity="error")
                else:
                    self.refresh_tree(focus_uuid=meta.uuid)

            self.push_screen(
                TaskEditModal(
                    "Aufgabe bearbeiten",
                    description=t.get("description", ""),
                    project=t.get("project", "") or "",
                    priority=t.get("priority", "") or "",
                    tags=list(old_tags),
                ),
                on_save,
            )

    def _rename_project_prefix(self, old_prefix: str, new_prefix: str) -> None:
        affected = self._tasks_under_project(old_prefix)
        for t in affected:
            uuid = t.get("uuid")
            if not uuid:
                continue
            cur = t.get("project") or ""
            suffix = cur[len(old_prefix) :]
            if new_prefix:
                updated = f"{new_prefix}{suffix}"
            else:
                updated = suffix.lstrip(".")
            ok, err = run_task([uuid, "modify", f"project:{updated}"])
            if not ok:
                self.notify(err, severity="error")
                break
        self.refresh_tree(focus_project=new_prefix or None)



    def action_outdent_item(self) -> None:
        _, meta = self._current_meta()
        if not meta:
            return
    
        if meta.kind == "task" and meta.uuid:
            cur = meta.project
            if not cur:
                self.notify("Aufgabe ist bereits auf oberster Ebene.")
                return
            new_proj = cur.rsplit(".", 1)[0] if "." in cur else ""
            ok, err = run_task([meta.uuid, "modify", f"project:{new_proj}"])
            if not ok:
                self.notify(err, severity="error")
            else:
                self.refresh_tree(focus_uuid=meta.uuid)
            return
    
        if meta.kind == "project":
            cur = meta.project
            parts = cur.split(".")
            if len(parts) < 2:
                self.notify("Gruppe ist bereits auf oberster Ebene.")
                return
            new_proj = ".".join([*parts[:-2], parts[-1]])
            self._rename_project_prefix(cur, new_proj)

    def action_indent_item(self) -> None:
        _, meta = self._current_meta()
        if not meta:
            return
    
        if meta.kind == "task" and meta.uuid:
            def on_group(new_proj: str | None) -> None:
                if new_proj is None or new_proj == meta.project:
                    return
                ok, err = run_task([meta.uuid, "modify", f"project:{new_proj}"])
                if not ok:
                    self.notify(err, severity="error")
                else:
                    self.refresh_tree(focus_uuid=meta.uuid)
    
            self.push_screen(
                GroupChooseModal(
                    "Aufgabe in Gruppe verschieben / neu anlegen:",
                    groups=self.all_projects,
                    current_group=meta.project,
                    initial_text="",
                ),
                on_group,
            )
            return
    
        if meta.kind == "project":
            old_proj = meta.project
            short_name = old_proj.rsplit(".", 1)[-1]
            parent_proj = old_proj.rsplit(".", 1)[0] if "." in old_proj else ""
            candidates = [
                g
                for g in self.all_projects
                if g != old_proj and not g.startswith(old_proj + ".") and g != parent_proj
            ]
    
            def on_move(target_parent: str | None) -> None:
                if target_parent is None:
                    return
                new_proj = f"{target_parent}.{short_name}" if target_parent else short_name
                if new_proj == old_proj:
                    return
                self._rename_project_prefix(old_proj, new_proj)
    
            self.push_screen(
                GroupChooseModal(
                    f"Gruppe '{short_name}' einordnen als Untergruppe von:",
                    groups=candidates,
                    current_group=parent_proj,
                    initial_text="",
                    allow_root=bool(parent_proj),
                ),
                on_move,
            )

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
from scripts.py.func.taskwarrior.load_tasks import load_tasks
from scripts.py.func.taskwarrior.run_task import run_task

from scripts.py.func.treedb.get_children import get_children
from scripts.py.func.treedb.get_descendant_uuids import get_descendant_uuids
from scripts.py.func.treedb.get_node import get_node
from scripts.py.func.treedb.move_node import move_node
from scripts.py.func.treedb.reconcile_with_taskwarrior import reconcile_with_taskwarrior
from scripts.py.func.treedb.rename_project_for_subtree import rename_project_for_subtree
from scripts.py.func.treedb.set_order import set_order
from scripts.py.func.treedb.set_parent import set_parent
from scripts.py.func.ui.confirm_modal import ConfirmModal

from scripts.py.func.ui.group_choose_modal import TASK_TARGET_PREFIX, GroupChooseModal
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


    def _priority_sort_key(self, t: dict[str, Any]) -> tuple[int, float, str]:
        # Fallback ordering, used only to rebuild positions on "Prio-Sort"
        # (action_reset_sort). Day-to-day sibling order is tree_nodes.position
        # (see scripts/py/func/treedb), not this key.
        prio = PRIO_ORDER.get(t.get("priority", ""), 3)
        urg = -float(t.get("urgency") or 0.0)
        return (prio, urg, str(t.get("description", "")).lower())
    def _order_for_display(self, uuids: list[str], tasks_by_uuid: dict[str, dict[str, Any]]) -> list[str]:
        # tree_nodes.position carries no completed/pending distinction, so
        # completed tasks are stable-sorted to the end here at display time,
        # keeping the relative order within each group unchanged.
        return sorted(
            uuids,
            key=lambda u: 1 if tasks_by_uuid.get(u, {}).get("status") == "completed" else 0,
        )
    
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
        tasks_by_uuid: dict[str, dict[str, Any]] = {
            str(t["uuid"]): t for t in tasks if t.get("uuid")
        }
        # Prune tree_nodes rows for tasks no longer present in Taskwarrior
        # (e.g. "task delete"/"task purge" run outside this app); cascades
        # to nested descendants automatically (see treedb schema).
        reconcile_with_taskwarrior(set(tasks_by_uuid))
        node_by_uuid: dict[str, tuple[str | None, str]] = {}
        for uuid, t in tasks_by_uuid.items():
            node = get_node(uuid)
            if node is None:
                # Newly seen task: register it as a top-level task in its
                # current Taskwarrior project.
                proj = (t.get("project") or "").strip()
                set_parent(uuid, None, proj)
                node = (None, proj)
            node_by_uuid[uuid] = node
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


        def add_task_subtree(parent_node: TreeNode[NodeMeta], t: dict[str, Any], proj_path: str) -> None:
            # Nested children (tree_nodes.parent_uuid) are Taskwarrior
            # tasks nested under another task rather than under a project;
            # Taskwarrior itself has no such concept (see treedb package).
            uuid = str(t.get("uuid") or "")
            child_tasks = [tasks_by_uuid[c] for c in get_children(uuid) if c in tasks_by_uuid]
            meta = NodeMeta(kind="task", project=proj_path, uuid=t.get("uuid"), task=t)
            if child_tasks:
                task_node = parent_node.add(self._format_task_label(t), data=meta, expand=True)
                for child_t in child_tasks:
                    if not self.show_completed and child_t.get("status") == "completed":
                        continue
                    add_task_subtree(task_node, child_t, proj_path)
            else:
                parent_node.add_leaf(self._format_task_label(t), data=meta)


        def add_task_subtree(parent_node: TreeNode[NodeMeta], t: dict[str, Any], proj_path: str) -> None:
            # Nested children (tree_nodes.parent_uuid) are Taskwarrior tasks
            # nested under another task rather than under a project;
            # Taskwarrior itself has no such concept (see treedb package).
            uuid = str(t.get("uuid") or "")
            child_uuids = self._order_for_display(get_children(uuid), tasks_by_uuid)
            meta = NodeMeta(kind="task", project=proj_path, uuid=t.get("uuid"), task=t)
            if child_uuids:
                task_node = parent_node.add(self._format_task_label(t), data=meta, expand=True)
                for child_uuid in child_uuids:
                    child_t = tasks_by_uuid.get(child_uuid)
                    if child_t is None:
                        continue
                    if not self.show_completed and child_t.get("status") == "completed":
                        continue
                    add_task_subtree(task_node, child_t, proj_path)
            else:
                parent_node.add_leaf(self._format_task_label(t), data=meta)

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
            top_level_uuids = self._order_for_display(get_children(None, proj_path), tasks_by_uuid)
            for uuid in top_level_uuids:
                t = tasks_by_uuid.get(uuid)
                if t is None:
                    continue
                if not self.show_completed and t.get("status") == "completed":
                    continue
                add_task_subtree(parent_node, t, proj_path)
        populate(tree.root, "")

        pct_all = round(total_done * 100 / total_all) if total_all > 0 else 0
        vis = "An" if self.show_completed else "Aus"
        self.query_one("#statusbar", Static).update(
            f"Gesamt: {total_done}/{total_all} ({pct_all}%)  |  Strg+↑/↓ (oder Shift+K/J): schieben  |  s: Prio-Sort  |  Erledigte (v): {vis} | Kopieren: Shift+Maus"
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
        # Completed siblings are skipped as move targets, matching the
        # "completed tasks sink to the bottom" display rule in
        # _order_for_display (tree_nodes.position itself is status-agnostic).
        open_uuids = {
            str(t["uuid"]) for t in self.tasks if t.get("status") != "completed" and t.get("uuid")
        }
        move_node(meta.uuid, direction, active_uuids=open_uuids)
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
        # Resets only this project's top-level order (parent_uuid IS NULL),
        # matching the previous per-project scope of this action; nested
        # task children keep their own existing order.
        top_level_in_proj = [
            t
            for t in self.tasks
            if (t.get("project") or "").strip() == proj
            and (get_node(str(t.get("uuid") or "")) or (None, ""))[0] is None
        ]
        ordered_uuids = [
            str(t["uuid"])
            for t in sorted(top_level_in_proj, key=self._priority_sort_key)
            if t.get("uuid")
        ]
        if not ordered_uuids:
            self.notify("Keine Aufgaben zum Sortieren in dieser Gruppe.")
            return
        set_order(ordered_uuids)
        self.notify(f"Gruppe '{proj or 'Oberste Ebene'}' wieder nach Priorität sortiert.")
        self.refresh_tree(
            focus_uuid=meta.uuid if meta.kind == "task" else None,
            focus_project=meta.project if meta.kind == "project" else None,
        )
        
    def action_toggle_done(self) -> None:
        _, meta = self._current_meta()
        if not meta:
            return




        if meta.kind == "task" and meta.task and meta.uuid:
            # get_descendant_uuids excludes the root uuid, so prepend meta.uuid.
            subtree_uuids = list(
                dict.fromkeys([meta.uuid, *get_descendant_uuids(meta.uuid)])
            )
            tasks_by_uuid = {
                str(item["uuid"]): item for item in self.tasks if item.get("uuid")
            }
            present_uuids = [u for u in subtree_uuids if u in tasks_by_uuid]
            open_uuids = [
                u for u in present_uuids if tasks_by_uuid[u].get("status") != "completed"
            ]
            done_uuids = [
                u for u in present_uuids if tasks_by_uuid[u].get("status") == "completed"
            ]

            target_uuids = open_uuids if open_uuids else done_uuids
            if not target_uuids:
                return
            is_completing = bool(open_uuids)
            cmd_tail = ["done"] if is_completing else ["modify", "status:pending"]

            def apply_toggle(confirmed: bool | None) -> None:
                if not confirmed:
                    return
                ok, err = run_task([*target_uuids, *cmd_tail])
                if not ok:
                    self.notify(err, severity="error")
                else:
                    self.refresh_tree(focus_uuid=meta.uuid)

            if len(target_uuids) > 1:
                action_label = "complete" if is_completing else "reopen"
                self.push_screen(
                    ConfirmModal(
                        f"Really {action_label} all [bold]{len(target_uuids)}[/bold] "
                        f"tasks in this subtree?"
                    ),
                    apply_toggle,
                )
            else:
                apply_toggle(True)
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
            ok, err = rename_project_for_subtree(meta.uuid, new_proj)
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
            excluded_uuids = {meta.uuid, *get_descendant_uuids(meta.uuid)}
            node_info = get_node(meta.uuid)
            current_parent_uuid = node_info[0] if node_info else None
            target_project_by_uuid: dict[str, str] = {}
            task_targets: list[tuple[str, str]] = []
            for item in self.tasks:
                uid = str(item.get("uuid") or "")
                if not uid or uid in excluded_uuids:
                    continue
                proj = (item.get("project") or "").strip()
                desc = (item.get("description") or "").strip() or uid[:8]
                label = f"{desc}  [{proj}]" if proj else desc
                target_project_by_uuid[uid] = proj
                task_targets.append((uid, label))

            def on_group(selected: str | None) -> None:
                if selected is None:
                    return
                if selected.startswith(TASK_TARGET_PREFIX):
                    target_uuid = selected[len(TASK_TARGET_PREFIX) :]
                    if target_uuid not in target_project_by_uuid:
                        return
                    target_project = target_project_by_uuid[target_uuid]
                    if meta.project != target_project:
                        ok, err = rename_project_for_subtree(meta.uuid, target_project)
                        if not ok:
                            self.notify(err, severity="error")
                            return
                    set_parent(meta.uuid, target_uuid, target_project)
                    self.refresh_tree(focus_uuid=meta.uuid)
                    return
                if selected == meta.project and current_parent_uuid is None:
                    return
                if selected != meta.project:
                    ok, err = rename_project_for_subtree(meta.uuid, selected)
                    if not ok:
                        self.notify(err, severity="error")
                        return
                # Choosing a project group un-nests the task to that group's top level.
                set_parent(meta.uuid, None, selected)
                self.refresh_tree(focus_uuid=meta.uuid)

            self.push_screen(
                GroupChooseModal(
                    "Move task to group or parent task:",
                    groups=self.all_projects,
                    current_group=meta.project,
                    initial_text="",
                    allow_root=True,
                    task_targets=task_targets,
                    current_parent_uuid=current_parent_uuid,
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

    def action_nest_under_previous(self) -> None:
        """Make the selected task a child of the task immediately above it
        at the same level."""
        tree = self.query_one(TaskTree)
        node = tree.cursor_node
        if node is None or node.data is None or node.data.kind != "task" or not node.data.uuid:
            self.notify("Bitte eine einzelne Aufgabe markieren.")
            return
        siblings = node.parent.children if node.parent is not None else []
        idx = siblings.index(node)
        if idx == 0:
            self.notify("Keine vorherige Aufgabe auf dieser Ebene.")
            return
        previous = siblings[idx - 1]
        if previous.data is None or previous.data.kind != "task" or not previous.data.uuid:
            self.notify("Vorheriges Element ist keine Aufgabe.")
            return
        if node.data.project != previous.data.project:
            ok, err = rename_project_for_subtree(node.data.uuid, previous.data.project)
            if not ok:
                self.notify(err, severity="error")
                return
        set_parent(node.data.uuid, previous.data.uuid, previous.data.project)
        self.refresh_tree(focus_uuid=node.data.uuid)
    def action_unnest_task(self) -> None:
        """Move the selected task back to the top level of its current
        Taskwarrior project."""
        _, meta = self._current_meta()
        if not meta or meta.kind != "task" or not meta.uuid:
            self.notify("Bitte eine einzelne Aufgabe markieren.")
            return
        set_parent(meta.uuid, None, meta.project)
        self.refresh_tree(focus_uuid=meta.uuid)

"""
Review generated or slugified names before renaming files at a fixed directory.
"""

from __future__ import annotations

from pathlib import Path
import threading
from typing import TYPE_CHECKING

from gi.repository import Gio, GLib, GObject, Gtk

from .bulk_rename import RenamePreview, RenameRequest, RenameResult, preview_renames
from .duplicates import ScanIssue

if TYPE_CHECKING:
    from .window import DakkarWindow


PREVIEW_RESPONSE = 1
RENAME_RESPONSE = 2
STOP_RESPONSE = 3
SLUG_STYLES = {2: "filename", 3: "url"}


class RenameRow(GObject.Object):
    selected = GObject.Property(type=bool, default=True)

    def __init__(self, request: RenameRequest) -> None:
        super().__init__()
        self.request = request
        self.status = "Ready"


class RenameDialog(Gtk.Dialog):
    """
    Keep generated names fixed until a new preview is explicitly requested.
    """

    def __init__(self, parent: DakkarWindow, root: Path) -> None:
        super().__init__(title="Rename files", transient_for=parent, modal=True)
        if parent.has_css_class("dakkar-high-contrast"):
            self.add_css_class("dakkar-high-contrast")
        self.set_default_size(900, 600)
        self.set_size_request(560, 380)
        self.owner = parent
        self.root = root
        self._closed = False
        self._busy = False
        self._ready = False
        self._bulk_selection = False
        self._generation = 0
        self._cancelled = threading.Event()
        self._operation_cancellable: Gio.Cancellable | None = None
        self._rows: list[RenameRow] = []
        self._issues: tuple[ScanIssue, ...] = ()

        self.close_button = self.add_button("_Close", Gtk.ResponseType.CLOSE)
        self.stop_button = self.add_button("_Stop", STOP_RESPONSE)
        self.preview_button = self.add_button("_Preview names", PREVIEW_RESPONSE)
        self.rename_button = self.add_button("_Rename selected files", RENAME_RESPONSE)
        self.set_default_response(PREVIEW_RESPONSE)
        content = self.get_content_area()
        content.set_spacing(10)
        for side in ("top", "bottom", "start", "end"):
            getattr(content, f"set_margin_{side}")(12)
        content.append(Gtk.Label(label=f"Directory: {root}", xalign=0, wrap=True, selectable=True))
        content.append(Gtk.Label(
            label="Only immediate regular files are reviewed. Directories and symbolic links are excluded.",
            xalign=0, wrap=True,
        ))
        self.controls = Gtk.Grid(column_spacing=12, row_spacing=8)
        self.operation = Gtk.DropDown.new_from_strings([
            "Append UUID4T8", "Replace basename with UUID4T8",
            "Slugify filenames", "Slugify filenames (URL style)",
        ])
        self.letter_case = Gtk.DropDown.new_from_strings(["Lowercase", "Uppercase"])
        self.letter_case.set_tooltip_text(
            "Applies to UUID4T8 identifiers. Slug styles determine their own letter case."
        )
        for index, (label, widget) in enumerate((("_Operation", self.operation), ("Letter _case", self.letter_case))):
            heading = Gtk.Label(label=label, use_underline=True, xalign=0)
            heading.set_mnemonic_widget(widget)
            self.controls.attach(heading, 0, index, 1, 1)
            self.controls.attach(widget, 1, index, 1, 1)
            widget.connect("notify::selected", self._settings_changed)
        self.include_hidden = Gtk.CheckButton(label="Include _hidden files", use_underline=True)
        self.include_hidden.connect("toggled", self._settings_changed)
        self.controls.attach(self.include_hidden, 0, 2, 2, 1)
        content.append(self.controls)
        self.naming_hint = Gtk.Label(
            label="The final extension and leading dots are preserved. Every UUID4T8 contains at least one letter.",
            xalign=0, wrap=True,
        )
        content.append(self.naming_hint)
        progress = Gtk.Box(spacing=8)
        self.spinner = Gtk.Spinner()
        self.status = Gtk.Label(label="Select Preview names to review proposed renames.", xalign=0, wrap=True, hexpand=True)
        progress.append(self.spinner)
        progress.append(self.status)
        content.append(progress)

        self.model = Gio.ListStore.new(RenameRow)
        self.table = Gtk.ColumnView(model=Gtk.NoSelection(model=self.model))
        for column_name in ("Select", "Current name", "Proposed name", "Result"):
            factory = Gtk.SignalListItemFactory()
            factory.connect("setup", self._setup_cell, column_name)
            factory.connect("bind", self._bind_cell, column_name)
            factory.connect("unbind", self._unbind_cell)
            column = Gtk.ColumnViewColumn(title=column_name, factory=factory)
            column.set_expand(column_name in {"Current name", "Proposed name"})
            column.set_resizable(True)
            self.table.append_column(column)
        scroll = Gtk.ScrolledWindow(vexpand=True, hexpand=True, min_content_height=140)
        scroll.set_child(self.table)
        content.append(scroll)
        selection = Gtk.Box(spacing=8)
        self.select_all_button = Gtk.Button(label="Select _all", use_underline=True)
        self.select_none_button = Gtk.Button(label="_Deselect all", use_underline=True)
        self.regenerate_button = Gtk.Button(label="Re_generate IDs", use_underline=True)
        self.select_all_button.connect("clicked", lambda *_: self._select_all(True))
        self.select_none_button.connect("clicked", lambda *_: self._select_all(False))
        self.regenerate_button.connect("clicked", lambda *_: self._preview())
        self.selection_label = Gtk.Label(xalign=0, wrap=True, hexpand=True)
        for widget in (self.select_all_button, self.select_none_button, self.regenerate_button, self.selection_label):
            selection.append(widget)
        content.append(selection)
        self.details = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        details_scroll = Gtk.ScrolledWindow(min_content_height=80)
        details_scroll.set_child(self.details)
        self.details_expander = Gtk.Expander(label="Preview and operation details")
        self.details_expander.set_child(details_scroll)
        self.details_expander.set_visible(False)
        content.append(self.details_expander)
        content.append(Gtk.Label(
            label="Existing names are never overwritten. Completed renames can be undone together during this session (Ctrl+Z).",
            xalign=0, wrap=True,
        ))
        self._monitor_handler = parent.operations.monitor.connect("changed", self._update_controls)
        self.connect("response", self._response)
        self.connect("close-request", self._close_requested)
        self._update_controls()

    def _setup_cell(self, _factory, item, column_name: str) -> None:
        child = Gtk.CheckButton() if column_name == "Select" else Gtk.Label(xalign=0, wrap=True, selectable=True)
        child.set_margin_top(5)
        child.set_margin_bottom(5)
        item.set_child(child)

    def _bind_cell(self, _factory, item, column_name: str) -> None:
        row = item.get_item()
        child = item.get_child()
        if column_name == "Select":
            child.update_property([Gtk.AccessibleProperty.LABEL], [f"Rename {row.request.source.name}"])
            item._selection_binding = row.bind_property(
                "selected", child, "active",
                GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE,
            )
        else:
            text = {"Current name": row.request.source.name, "Proposed name": row.request.target_name, "Result": row.status}
            child.set_text(text[column_name])

    def _unbind_cell(self, _factory, item) -> None:
        binding = getattr(item, "_selection_binding", None)
        if binding is not None:
            binding.unbind()
            item._selection_binding = None

    def _settings_changed(self, *_arguments) -> None:
        self._ready = False
        self.status.set_text("Settings changed. Select Preview names to prepare a new review.")
        self._update_controls()

    def _select_all(self, selected: bool) -> None:
        self._bulk_selection = True
        for row in self._rows:
            row.selected = selected
        self._bulk_selection = False
        self._update_controls()

    def _update_controls(self, *_arguments) -> None:
        if self._closed or self._bulk_selection:
            return
        count = sum(row.selected for row in self._rows)
        ready = self._ready and not self._busy
        slug_style = SLUG_STYLES.get(self.operation.get_selected())
        self.letter_case.set_sensitive(slug_style is None)
        if slug_style is None:
            self.naming_hint.set_text(
                "The final extension and leading dots are preserved. Every UUID4T8 contains at least one letter."
            )
        else:
            style_description = (
                "Basenames preserve case and use underscores for whitespace."
                if slug_style == "filename" else
                "Basenames use lowercase text and hyphens for whitespace."
            )
            self.naming_hint.set_text(
                f"{style_description} Accents and punctuation are removed. "
                "The final extension and leading dots are preserved. Unchanged names are omitted."
            )
        self.selection_label.set_text(f"{count} of {len(self._rows)} files selected")
        self.rename_button.set_sensitive(ready and count > 0 and not self.owner.operations.monitor.busy)
        self.table.set_sensitive(ready)
        self.select_all_button.set_sensitive(ready and bool(self._rows))
        self.select_none_button.set_sensitive(ready and bool(self._rows))
        self.regenerate_button.set_sensitive(ready and bool(self._rows) and slug_style is None)
        self.controls.set_sensitive(not self._busy)
        self.preview_button.set_sensitive(not self._busy)
        self.stop_button.set_sensitive(self._busy)
        self.spinner.set_spinning(self._busy)
        self.close_button.set_label("Cancel and _close" if self._busy else "_Close")

    def _response(self, _dialog, response: int) -> None:
        if response == PREVIEW_RESPONSE and not self._busy:
            self._preview()
        elif response == RENAME_RESPONSE and self.rename_button.get_sensitive():
            self._rename_selected()
        elif response == STOP_RESPONSE:
            self._stop()
        elif response in (Gtk.ResponseType.CLOSE, Gtk.ResponseType.CANCEL, Gtk.ResponseType.DELETE_EVENT):
            self.close_review()

    def _preview(self) -> None:
        if self._busy or self._closed:
            return
        self._generation += 1
        generation = self._generation
        self._cancelled = threading.Event()
        cancelled = self._cancelled
        replace_basename = self.operation.get_selected() == 1
        uppercase = self.letter_case.get_selected() == 1
        slug_style = SLUG_STYLES.get(self.operation.get_selected())
        include_hidden = self.include_hidden.get_active()
        self._ready = False
        self._busy = True
        self._rows = []
        self.model.remove_all()
        self._set_details("")
        self.status.set_text("Preparing names…")
        self._update_controls()

        def run() -> None:
            try:
                result = preview_renames(
                    self.root, replace_basename, uppercase, include_hidden, cancelled.is_set,
                    slug_style=slug_style,
                )
            except Exception as error:
                # Always complete the worker boundary so that controls recover.
                result = RenamePreview(issues=(ScanIssue(self.root, str(error)),))
            GLib.idle_add(self._preview_done, generation, result)

        threading.Thread(target=run, name="dakkar-rename-preview", daemon=True).start()

    def _preview_done(self, generation: int, result: RenamePreview) -> bool:
        if self._closed or generation != self._generation:
            return GLib.SOURCE_REMOVE
        self._issues = result.issues
        self._rows = [RenameRow(request) for request in result.requests] if not result.cancelled else []
        for row in self._rows:
            row.connect("notify::selected", self._update_controls)
        self.model.splice(0, self.model.get_n_items(), self._rows)
        self._ready = not result.cancelled
        self._busy = False
        self.status.set_text(
            "Preview cancelled." if result.cancelled else
            f"Preview ready: {len(self._rows)} files; {len(result.issues)} issues. Review names before confirming."
        )
        self._set_details("\n".join(f"{issue.path}: {issue.reason}" for issue in result.issues))
        self._update_controls()
        return GLib.SOURCE_REMOVE

    def _rename_selected(self) -> None:
        requests = tuple(row.request for row in self._rows if row.selected)
        if not requests or not self.rename_button.get_sensitive():
            return
        self._busy = True
        self._update_controls()
        self.status.set_text("Revalidating and renaming selected files…")
        self._operation_cancellable = self.owner.operations.rename_files(requests, self._rename_done, self._progress)

    def _progress(self, label: str, completed: int, total: int) -> None:
        if not self._closed:
            self.status.set_text(f"Renaming: {completed} of {total}. {label}")

    def _rename_done(self, result: RenameResult) -> None:
        self.owner.files_renamed(result)
        self._operation_cancellable = None
        if self._closed:
            return
        self._ready = False
        self._busy = False
        outcomes = {item.request: item for item in result.outcomes}
        self._bulk_selection = True
        for row in self._rows:
            outcome = outcomes.get(row.request)
            row.status = outcome.status.capitalize() if outcome else "Not selected"
            row.selected = False
        self._bulk_selection = False
        self.model.splice(0, self.model.get_n_items(), self._rows)
        self.status.set_text(f"{result.summary}. Select Preview names to prepare another review.")
        details = [f"{issue.path}: {issue.reason}" for issue in self._issues]
        details.extend(
            f"{item.request.source.name} → {item.request.target_name}: {item.status}. {item.reason}"
            for item in result.outcomes
        )
        if result.error:
            details.append(result.error)
        self._set_details("\n".join(details))
        self._update_controls()

    def _set_details(self, text: str) -> None:
        self.details.get_buffer().set_text(text)
        self.details_expander.set_visible(bool(text))

    def _stop(self) -> None:
        self._cancelled.set()
        if self._operation_cancellable is not None:
            self._operation_cancellable.cancel()
        self.stop_button.set_sensitive(False)
        self.status.set_text("Stopping; completed renames will be retained for undo…")

    def _close_requested(self, _dialog) -> bool:
        self.close_review()
        return True

    def close_review(self) -> None:
        """
        Cancel pending work while allowing completed operations to update history.
        """

        if self._closed:
            return
        self._closed = True
        self._cancelled.set()
        if self._operation_cancellable is not None:
            self._operation_cancellable.cancel()
        self.owner.operations.monitor.disconnect(self._monitor_handler)
        self.owner._rename_dialogs.discard(self)
        self.destroy()

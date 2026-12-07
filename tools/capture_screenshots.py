#!/usr/bin/env python3
"""
Capture Dakkar showcase scenes on an isolated virtual desktop.

Usage:
    capture_screenshots.py [--output=<path>] [--scenes=<names>] [--timeout=<seconds>]
    capture_screenshots.py --list-scenes
    capture_screenshots.py (-h | --help)
    capture_screenshots.py --version

Options:
    -h --help            Show this help text.
    --version            Show the script version.
    --output=<path>      Create a new output directory; an existing path is refused.
                        Default: a UTC-prefixed directory below /tmp.
    --scenes=<names>     Comma-separated scene names, or all [default: all].
    --timeout=<seconds>  Maximum wait for each interface state [default: 30].
    --list-scenes       List available scenes without starting a desktop.

Requires the system Python with Dakkar dependencies, Bubblewrap, Xvfb,
xauth, dbus-run-session and ImageMagick. No personal desktop or home directory
is exposed to the capture process. Namespace isolation is mandatory.
Successful PNGs are also copied to media/ at the working directory using
stable dakkar-<scene>.png names, replacing matching images from earlier runs.
"""

from __future__ import annotations

import ctypes
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

from docopt import docopt


__VERSION__ = "2026-12-03T0000Z"
REPOSITORY_PATH = Path(__file__).resolve().parents[1]
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 900
SYNTHETIC_MODIFIED_TIME = 1793491200
SCENES = {
    "grid": "Grid view with synthetic artwork and directory counts",
    "list": "List view with file sizes, types and modification times",
    "expandable": "Expanded nested directories",
    "tabs-panes": "Several tabs and two directory panes",
    "directory-menu": "Directory context menu",
    "breadcrumb-menu": "Breadcrumb context menu",
    "create-directory": "Create directory with generated-name controls",
    "create-file": "Create file with generated-name controls",
    "rename-uuid": "Preview UUID4T8 filename changes",
    "rename-slugs": "Preview slugified filenames",
    "grid-settings": "Grid appearance controls",
}


def select_scenes(value: str) -> list[str]:
    """
    Validate a scene selection, preserving order without duplicates.
    """

    names = list(SCENES) if value == "all" else list(dict.fromkeys(value.split(",")))
    unknown = set(names) - SCENES.keys()
    if unknown:
        raise ValueError(f"Unknown screenshot scenes: {', '.join(sorted(unknown))}. Use --list-scenes.")
    return names


def repository_state() -> dict:
    """
    Record the source revision without including remote URLs or author details.
    """

    def git(*arguments: str) -> str:
        return subprocess.check_output(
            ["git", "-C", str(REPOSITORY_PATH), *arguments],
            text=True, stderr=subprocess.DEVNULL,
        ).strip()

    try:
        return {"commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain"))}
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "dirty": None}


def sandbox_command(staging_path: Path, output_path: Path) -> list[str]:
    """
    Build an isolated filesystem exposing only runtime files, source and output.
    """

    command = [
        "bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
        "--ro-bind", "/usr", "/usr",
    ]
    for name in ("bin", "sbin", "lib", "lib64"):
        path = Path("/") / name
        if path.is_symlink():
            command.extend(["--symlink", os.readlink(path), str(path)])
        elif path.is_dir():
            command.extend(["--ro-bind", str(path), str(path)])
    command.extend([
        "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
        "--dir", "/home/demo", "--dir", "/run/user/demo",
        "--chmod", "0700", "/run/user/demo", "--dir", "/etc/dbus-1/session.d",
        "--ro-bind", str(staging_path / "passwd"), "/etc/passwd",
        "--ro-bind", str(staging_path / "group"), "/etc/group",
        "--ro-bind", str(staging_path / "app"), "/app",
        "--bind", str(output_path), "/output", "--chdir", "/app",
    ])
    for name in ("/etc/fonts", "/etc/ld.so.cache"):
        if Path(name).exists():
            command.extend(["--ro-bind", name, name])
    environment = {
        "PATH": "/app/bin:/usr/bin:/bin", "HOME": "/home/demo", "USER": "demo", "LOGNAME": "demo",
        "XDG_CONFIG_HOME": "/home/demo/.config", "XDG_CACHE_HOME": "/home/demo/.cache",
        "XDG_DATA_HOME": "/home/demo/.local/share", "XDG_STATE_HOME": "/home/demo/.local/state",
        "XDG_RUNTIME_DIR": "/run/user/demo", "LANG": "C.UTF-8", "TZ": "UTC",
        "PYTHONPATH": "/app", "PYTHONDONTWRITEBYTECODE": "1",
        "GDK_BACKEND": "x11", "GSK_RENDERER": "cairo", "GDK_SCALE": "1", "GDK_DPI_SCALE": "1",
        "GSETTINGS_BACKEND": "memory", "GIO_USE_VFS": "local", "GIO_USE_VOLUME_MONITOR": "unix",
        "GTK_THEME": "Adwaita:dark", "GTK_CSD": "1", "GTK_A11Y": "none", "GTK_IM_MODULE": "simple",
    }
    for name, value in environment.items():
        command.extend(["--setenv", name, value])
    command.extend([
        "/usr/bin/dbus-run-session", "--config-file=/app/session.conf", "--", "/usr/bin/xvfb-run", "-a",
        "-s", f"-screen 0 {SCREEN_WIDTH}x{SCREEN_HEIGHT}x24 -nolisten tcp",
        "/usr/bin/python3", "/app/tools/capture_screenshots.py", "--worker",
    ])
    return command


def write_gallery(output_path: Path, manifest: dict) -> None:
    """
    Write a local contact sheet linking each successful capture.
    """

    cards = []
    for result in manifest.get("scenes", []):
        caption = html.escape(SCENES[result["name"]])
        if result["status"] == "ok":
            filename = html.escape(result["filename"], quote=True)
            cards.append(f'<figure><a href="{filename}"><img src="{filename}" alt="{caption}"></a>'
                         f'<figcaption>{caption}</figcaption></figure>')
        else:
            cards.append(f'<p>{caption}: {html.escape(result["error"])}</p>')
    page = (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width"><title>Dakkar screenshots</title>'
        '<style>body{font:16px sans-serif;background:#171a20;color:#f3f4f6;max-width:1400px;'
        'margin:2em auto;padding:0 1em}main{display:grid;grid-template-columns:repeat(auto-fit,'
        'minmax(320px,1fr));gap:1em}figure{margin:0}img{width:100%}figcaption{padding:.6em 0}</style>'
        '<h1>Dakkar screenshots</h1><p>Real application views using synthetic demonstration files.</p>'
        f'<p>Capture status: {html.escape(manifest["status"])}. <a href="capture.log">Capture log</a></p>'
        '<main>' + "\n".join(cards) + '</main></html>'
    )
    (output_path / "index.html").write_text(page, encoding="utf-8")


def capture(options: dict) -> int:
    """
    Stage source and run captures without exposing the calling desktop session.
    """

    scenes = select_scenes(options["--scenes"])
    timeout_seconds = float(options["--timeout"])
    if not 1 <= timeout_seconds <= 300:
        raise ValueError("The timeout must be between 1 and 300 seconds.")
    required = ("bwrap", "Xvfb", "xvfb-run", "xauth", "dbus-run-session", "import", "awk")
    missing = [name for name in required if shutil.which(name) is None]
    if missing:
        raise ValueError(f"Missing screenshot dependencies: {', '.join(missing)}. See README screenshot setup.")
    created = datetime.now(timezone.utc)
    timestamp = created.strftime("%Y-%m-%dT%H%M%SZ")
    tag = str(uuid.uuid4())[:8]
    while not any(character.isalpha() for character in tag):
        tag = str(uuid.uuid4())[:8]
    output_path = Path(options["--output"] or f"/tmp/{timestamp}_dakkar-screenshots_{tag}").expanduser().absolute()
    manifest = {
        "created_utc": created.isoformat(), "source": repository_state(),
        "screen": [SCREEN_WIDTH, SCREEN_HEIGHT], "isolation": "bubblewrap, private D-Bus and Xvfb",
        "selected_scenes": scenes, "timeout_seconds": timeout_seconds, "scenes": [],
    }
    output_path.mkdir(parents=True, exist_ok=False)
    manifest_path = output_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Screenshot output: {output_path}", flush=True)
    with tempfile.TemporaryDirectory(prefix="dakkar-capture-") as temporary:
        staging_path = Path(temporary)
        app_path = staging_path / "app"
        if any(path.is_symlink() for path in (REPOSITORY_PATH / "dakkar").rglob("*")):
            raise ValueError("Symbolic links at the source package are refused; stage regular source files for capture.")
        shutil.copytree(REPOSITORY_PATH / "dakkar", app_path / "dakkar",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (app_path / "tools").mkdir()
        for name in ("capture_screenshots.py", "prepare_screenshot_directory.py"):
            shutil.copyfile(REPOSITORY_PATH / "tools" / name, app_path / "tools" / name)
        # Resolve alternatives without exposing the host /etc tree.
        (app_path / "bin").mkdir()
        for name in ("awk", "import"):
            executable_path = Path(shutil.which(name)).resolve()
            if not executable_path.is_relative_to("/usr"):
                raise ValueError(f"The {name} executable must be installed below /usr: {executable_path}")
            (app_path / "bin" / name).symlink_to(executable_path)
        # Desktop services are unnecessary for these scenes. Excluding service
        # activation also prevents incidental portal and volume-monitor daemons.
        (app_path / "session.conf").write_text(
            '<busconfig><type>session</type><listen>unix:tmpdir=/tmp</listen><auth>EXTERNAL</auth>'
            '<policy context="default"><allow send_destination="*" eavesdrop="true"/>'
            '<allow eavesdrop="true"/><allow own="*"/></policy></busconfig>\n', encoding="utf-8",
        )
        (staging_path / "passwd").write_text(
            f"demo:x:{os.getuid()}:{os.getgid()}:Demonstration user:/home/demo:/bin/sh\n", encoding="utf-8",
        )
        (staging_path / "group").write_text(f"demo:x:{os.getgid()}:\n", encoding="utf-8")
        with (output_path / "capture.log").open("w", encoding="utf-8") as log:
            try:
                completed = subprocess.run(
                    sandbox_command(staging_path, output_path), stdout=log, stderr=subprocess.STDOUT,
                    timeout=120 + len(scenes) * (timeout_seconds * 6 + 10), check=False,
                    env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
                )
                return_code = completed.returncode
            except subprocess.TimeoutExpired:
                log.write("\nScreenshot runner exceeded its overall deadline.\n")
                return_code = 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["status"] = "ok" if return_code == 0 else "failed"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    write_gallery(output_path, manifest)
    media_path = Path.cwd() / "media"
    copied_count = copy_screenshots(output_path, manifest, media_path)
    if copied_count:
        print(f"Copied {copied_count} screenshots to {media_path}")
    if return_code:
        print(f"Screenshot capture failed. See {output_path / 'capture.log'}. "
              "If namespace creation was refused, enable Bubblewrap user namespaces; no unisolated fallback is used.",
              file=sys.stderr)
        return 1
    print(f"Captured {len(manifest['scenes'])} scenes. Open {output_path / 'index.html'}")
    return 0


def copy_screenshots(output_path: Path, manifest: dict, media_path: Path) -> int:
    """
    Copy successful scenes under stable names, preserving other media files.

    Replace each destination atomically so an interrupted copy cannot leave
    a partial image. Failed and unselected scenes retain any existing image.
    """

    copied_count = 0
    for result in manifest.get("scenes", []):
        if result["status"] != "ok":
            continue
        scene = result["name"]
        if scene not in SCENES:
            raise ValueError(f"Unknown screenshot scene: {scene}")
        source_path = output_path / result["filename"]
        if source_path.parent != output_path or source_path.is_symlink():
            raise ValueError(f"Expected a regular screenshot at {output_path}: {source_path}")
        media_path.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=media_path, prefix=".dakkar-", suffix=".png", delete=False) as temporary:
            temporary_path = Path(temporary.name)
        try:
            shutil.copyfile(source_path, temporary_path)
            temporary_path.replace(media_path / f"dakkar-{scene}.png")
        finally:
            temporary_path.unlink(missing_ok=True)
        copied_count += 1
    return copied_count


def create_pdf(path: Path) -> None:
    """
    Write a small valid PDF containing only invented text.
    """

    stream = b"BT /F1 24 Tf 60 740 Td (Dakkar demonstration report) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    data = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    start = len(data)
    data.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        data.extend(f"{offset:010d} 00000 n \n".encode())
    data.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode())
    path.write_bytes(data)


def prepare_demo() -> Path:
    """
    Populate synthetic files and settings within the disposable filesystem.
    """

    from prepare_screenshot_directory import populate_showcase
    from gi.repository import GdkPixbuf, GnomeDesktop

    root = Path("/tmp/Dakkar-showcase")
    root.mkdir()
    populate_showcase(root)
    create_pdf(root / "Quarterly report.pdf")
    (root / ".hidden-example.txt").write_text("Synthetic hidden file.\n", encoding="utf-8")
    for name in ("Café report (final).txt", "Meeting notes 01.txt", "Design review & actions.txt"):
        (root / "Documents" / name).write_text("Synthetic document for rename previews.\n", encoding="utf-8")
    for path in root.glob("*.png"):
        shutil.copyfile(path, root / "Photography" / path.name)
    for index, path in enumerate(sorted(root.rglob("*"))):
        modified = SYNTHETIC_MODIFIED_TIME - index * 3600
        os.utime(path, (modified, modified))
    # Prepare genuine desktop-cache entries from the invented artwork. This
    # avoids depending on thumbnailer subprocesses supporting nested namespaces.
    factory = GnomeDesktop.DesktopThumbnailFactory.new(GnomeDesktop.DesktopThumbnailSize.LARGE)
    for path in sorted(root.rglob("*")):
        if path.suffix not in {".png", ".svg"}:
            continue
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 256, 256, True)
        factory.save_thumbnail(pixbuf, path.as_uri(), int(path.stat().st_mtime), None)
    for name in ("Documents", "Downloads", "Pictures"):
        (Path("/home/demo") / name).mkdir()
    config = Path("/home/demo/.config/gtk-4.0")
    config.mkdir(parents=True)
    (config / "bookmarks").write_text(f"{root.as_uri()} Showcase\n", encoding="utf-8")
    return root


class SceneRunner:
    """
    Drive the real GTK interface and capture its private X11 display.
    """

    def __init__(self, timeout_seconds: float) -> None:
        import gi

        gi.require_version("Gtk", "4.0")
        gi.require_version("Gdk", "4.0")
        gi.require_version("GdkX11", "4.0")
        from gi.repository import Gdk, GdkX11, Gio, GLib, Gtk
        from dakkar.application import DakkarApplication

        self.Gdk, self.GdkX11, self.Gio, self.GLib, self.Gtk = Gdk, GdkX11, Gio, GLib, Gtk
        self.timeout_seconds = timeout_seconds
        settings = Gtk.Settings.get_default()
        settings.set_property("gtk-enable-animations", False)
        settings.set_property("gtk-cursor-blink", False)
        settings.set_property("gtk-dialogs-use-header", True)
        settings.set_property("gtk-font-name", "DejaVu Sans 10")
        settings.set_property("gtk-icon-theme-name", "Adwaita")
        self.application = DakkarApplication(use_index=False)
        self.application.register(None)
        self.root = prepare_demo()
        self.window = None
        self.x11 = ctypes.CDLL("libX11.so.6")
        self.x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        self.x11.XOpenDisplay.restype = ctypes.c_void_p
        self.x11.XMoveWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int]
        self.x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        self.x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
        self.x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        self.x11.XDefaultRootWindow.restype = ctypes.c_ulong
        self.x11.XWarpPointer.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong,
                                        ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint,
                                        ctypes.c_int, ctypes.c_int]
        self.display = self.x11.XOpenDisplay(None)
        if not self.display:
            raise RuntimeError("The private X11 display could not be opened.")
        # Keep hover tooltips out of both window and popover captures.
        self.x11.XWarpPointer(self.display, 0, self.x11.XDefaultRootWindow(self.display),
                              0, 0, 0, 0, 1, SCREEN_HEIGHT - 2)
        self.x11.XSync(self.display, False)

    def settle(self, seconds: float = 0.25) -> None:
        deadline = time.monotonic() + seconds
        context = self.GLib.MainContext.default()
        while time.monotonic() < deadline:
            context.iteration(False)
            time.sleep(0.002)

    def wait(self, predicate, description: str) -> None:
        deadline = time.monotonic() + self.timeout_seconds
        while not predicate():
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Timed out waiting for {description}.")
            self.settle(0.02)

    def move_window(self, window, x: int, y: int) -> None:
        self.wait(lambda: window.get_mapped(), "window mapping")
        xid = self.GdkX11.X11Surface.get_xid(window.get_surface())
        self.x11.XMoveWindow(self.display, xid, x, y)
        self.x11.XSync(self.display, False)

    def ready(self, tab) -> None:
        self.wait(lambda: tab._directory_enumeration_complete, "directory enumeration")
        self.settle(0.7)
        tab._schedule_visible_thumbnails()
        self.wait(lambda: not tab._visible_thumbnail_timeout, "visible-cell allocation")
        self.wait(lambda: not self.window.thumbnails._waiting and not self.window.thumbnails._running,
                  "visible thumbnails")
        self.wait(lambda: not tab._inflight_directory_count_uris and not tab._directory_metadata_timeout,
                  "directory counts")
        self.settle()
        if tab.view_name == "grid":
            for cell in tab._grid_cells:
                item = getattr(cell, "_dakkar_item", None)
                if (item is not None and item.data.name.endswith(".png")
                        and tab._cell_intersects_viewport(cell, tab.grid_scrolled_window)
                        and self.window.thumbnails._textures.get((item.uri, item.data.modified)) is None):
                    raise RuntimeError(f"The synthetic image thumbnail was not displayed: {item.data.name}")

    def widgets(self, parent):
        yield parent
        child = parent.get_first_child()
        while child is not None:
            yield from self.widgets(child)
            child = child.get_next_sibling()

    def action(self, name: str, parameter=None) -> None:
        action = self.window.lookup_action(name)
        if action is None or not action.get_enabled():
            raise RuntimeError(f"Screenshot action is unavailable: {name}.")
        action.activate(parameter)

    def dialog(self):
        def candidates():
            return [window for window in self.Gtk.Window.list_toplevels()
                    if window.get_transient_for() is self.window and window.get_visible()]
        self.wait(lambda: bool(candidates()), "dialogue")
        dialog = candidates()[-1]
        self.settle()
        surface = dialog.get_surface()
        self.move_window(dialog, max(0, (SCREEN_WIDTH - surface.get_width()) // 2),
                         max(0, (SCREEN_HEIGHT - surface.get_height()) // 2))
        return dialog

    def prepare_scene(self, name: str) -> None:
        self.window = self.application.new_window(self.Gio.File.new_for_path(str(self.root)))
        self.window.set_default_size(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.move_window(self.window, 0, 0)
        tab = self.window.active_tab
        self.ready(tab)
        tab.grab_view_focus()
        allowed = {"file:///home/demo", "file:///home/demo/Documents", "file:///home/demo/Downloads",
                   "file:///home/demo/Pictures", self.root.as_uri(), "trash:///", "network:///"}
        if any(row.target_uri not in allowed for row in self.window._sidebar_rows):
            raise RuntimeError("An unexpected location was found in Places; capture refused.")
        if name == "list":
            self.action("list-view")
        elif name == "expandable":
            self.action("expandable-list-view")
            model = tab.expandable_model.model
            for position in range(model.get_n_items() - 1, -1, -1):
                row = model.get_item(position)
                if row.get_item().data.name in {"Documents", "Design assets"}:
                    row.set_expanded(True)
            expected_uris = [(self.root / name).as_uri() for name in ("Documents", "Design assets")]
            self.wait(lambda: all(uri in tab.expandable_model._branches
                                  and tab.expandable_model._branches[uri].loaded for uri in expected_uris),
                      "expanded directories")
        elif name == "tabs-panes":
            self.window.add_tab(self.Gio.File.new_for_path(str(self.root / "Documents")), make_active=False)
            self.window.open_location_in_pane(self.Gio.File.new_for_path(str(self.root / "Photography")))
            self.ready(self.window.active_tab)
        elif name == "directory-menu":
            item = next(tab.store.get_item(position) for position in range(tab.store.get_n_items())
                        if tab.store.get_item(position).data.name == "Documents")
            tab._select_item(item, tab.selection)
            popover = tab.grid_view._dakkar_context_popover
            popover.set_menu_model(tab._context_menu_model(item))
            cell = next(cell for cell in tab._grid_cells if getattr(cell, "_dakkar_item", None) is item)
            success, bounds = cell.compute_bounds(tab.grid_view)
            if not success:
                raise RuntimeError("The directory menu anchor could not be measured.")
            rectangle = self.Gdk.Rectangle()
            rectangle.x, rectangle.y = int(bounds.get_x() + 30), int(bounds.get_y() + 35)
            rectangle.width = rectangle.height = 1
            popover.set_pointing_to(rectangle)
            popover.popup()
        elif name == "breadcrumb-menu":
            button = self.window._path_buttons[-1]
            button._dakkar_context_gesture.emit("pressed", 1, button.get_width() / 2, button.get_height() / 2)
        elif name in {"create-directory", "create-file"}:
            self.action("new-directory" if name == "create-directory" else "new-file")
            self.dialog()
        elif name in {"rename-uuid", "rename-slugs"}:
            self.action("rename-files-at", self.GLib.Variant("s", (self.root / "Documents").as_uri()))
            dialog = self.dialog()
            dialog.operation.set_selected(2 if name == "rename-slugs" else 0)
            dialog.preview_button.emit("clicked")
            self.wait(lambda: dialog._ready and not dialog._busy, "rename preview")
        elif name == "grid-settings":
            button = next(widget for widget in self.widgets(self.window.header)
                          if isinstance(widget, self.Gtk.MenuButton) and widget.get_tooltip_text() == "Grid appearance")
            button.popup()
        self.settle(0.6)
        self.wait(lambda: not tab._selection_size_timeout, "selection-size inspection")
        self.wait(lambda: "calculating" not in tab.status_label.get_text(), "selection-size result")

    def close_scene(self) -> None:
        if self.window is None:
            return
        for widget in tuple(self.widgets(self.window)):
            if isinstance(widget, self.Gtk.Popover) and widget.get_visible():
                widget.popdown()
        self.settle(0.1)
        self.window._close_requested(self.window)
        for dialog in tuple(self.Gtk.Window.list_toplevels()):
            if dialog.get_transient_for() is self.window:
                dialog.destroy()
        self.window.destroy()
        self.window.operations._executor.shutdown(wait=True)
        self.window = None
        self.settle(0.1)

    def capture_scene(self, name: str, output_path: Path) -> None:
        try:
            self.prepare_scene(name)
            subprocess.run(["import", "-window", "root", "-silent", str(output_path)],
                           check=True, timeout=self.timeout_seconds)
            if not output_path.is_file() or output_path.stat().st_size < 1000:
                raise RuntimeError("The screenshot is missing or empty.")
        finally:
            self.close_scene()


def worker() -> int:
    """
    Capture selected scenes within the filesystem prepared by Bubblewrap.
    """

    if Path(__file__).resolve() != Path("/app/tools/capture_screenshots.py") or Path.home() != Path("/home/demo"):
        raise RuntimeError("The worker must be launched by the isolated screenshot runner.")
    manifest_path = Path("/output/manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    runner = SceneRunner(manifest["timeout_seconds"])
    manifest["gtk_version"] = ".".join(str(getattr(runner.Gtk, f"get_{part}_version")())
                                        for part in ("major", "minor", "micro"))
    manifest["font"] = "DejaVu Sans 10"
    manifest["theme"] = "Adwaita dark"
    try:
        for index, name in enumerate(manifest["selected_scenes"], 1):
            filename = f"{index:02d}-{name}.png"
            print(f"Capturing {name}", flush=True)
            result = {"name": name, "filename": filename}
            try:
                runner.capture_scene(name, Path("/output") / filename)
                result["status"] = "ok"
            except Exception as error:
                result.update(status="failed", error=f"{type(error).__name__}: {error}")
                print(result["error"], file=sys.stderr, flush=True)
            manifest["scenes"].append(result)
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    finally:
        runner.x11.XCloseDisplay(runner.display)
    return int(any(result["status"] != "ok" for result in manifest["scenes"]))


def main() -> int:
    """
    Parse options and return a non-zero status for incomplete captures.
    """

    if sys.argv[1:] == ["--worker"]:
        return worker()
    options = docopt(__doc__, version=__VERSION__)
    if options["--list-scenes"]:
        for name, description in SCENES.items():
            print(f"{name:20} {description}")
        return 0
    try:
        return capture(options)
    except (OSError, ValueError) as error:
        print(f"dakkar screenshots: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

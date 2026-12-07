# Dakkar

Dakkar is a Python GNOME file browser with grid, list and expandable-list views, windows, tabs, panes, and optional position and colour ranking visualisations.

<table>
    <tr>
        <td width="50%"><img src="media/dakkar-grid.png" alt="Grid view with artwork and directory counts"></td>
        <td width="50%"><img src="media/dakkar-directory-menu.png" alt="Directory context menu"></td>
    </tr>
    <tr>
        <td width="50%"><img src="media/dakkar-list.png" alt="List view with file details"></td>
        <td width="50%"><img src="media/dakkar-breadcrumb-menu.png" alt="Breadcrumb context menu"></td>
    </tr>
    <tr>
        <td width="50%"><img src="media/dakkar-expandable.png" alt="Expanded nested directories"></td>
        <td width="50%"><img src="media/dakkar-create-directory.png" alt="Create directory dialogue"></td>
    </tr>
    <tr>
        <td width="50%"><img src="media/dakkar-tabs-panes.png" alt="Multiple tabs and directory panes"></td>
        <td width="50%"><img src="media/dakkar-create-file.png" alt="Create file dialogue"></td>
    </tr>
    <tr>
        <td width="50%"><img src="media/dakkar-rename-uuid.png" alt="UUID4T8 renaming preview"></td>
        <td width="50%"><img src="media/dakkar-rename-slugs.png" alt="Slugified filename preview"></td>
    </tr>
    <tr>
        <td width="50%"><img src="media/dakkar-grid-settings.png" alt="Grid appearance controls"></td>
        <td width="50%"></td>
    </tr>
</table>

## Screenshots

`tools/capture_screenshots.py` captures the source checkout on a private virtual desktop using synthetic files. The runner uses Bubblewrap namespaces, a private D-Bus session and Xvfb. Personal home directories, desktop sockets, bookmarks, mounted drives and network access are excluded. Source is copied to a read-only location, and only the newly created output directory is writable outside the disposable environment. Namespace isolation is required; there is no fallback to the personal desktop.

Install the screenshot tools alongside the application dependencies:

```Bash
sudo apt install bubblewrap xvfb xauth dbus imagemagick fonts-dejavu-core adwaita-icon-theme
```

Generate the complete collection after a commit or before reviewing changes:

```Bash
/usr/bin/python3 tools/capture_screenshots.py
```

The printed output path is a UTC-prefixed directory below `/tmp`, containing PNGs, an `index.html` contact sheet, `manifest.json` and `capture.log`. The manifest records the commit, whether the working tree has uncommitted changes, GTK version and individual scene results. Captures use a 1280 × 900 display, Adwaita dark appearance, DejaVu Sans and scale factor one. The demonstration includes invented text, a PDF and generated artwork; image thumbnails are prepared at a private desktop cache before the application is opened. GTK, icon and font versions can affect rendering; UUID4T8 previews contain freshly generated identifiers. The virtual desktop has no window manager, so dialogues may lack the external title bars supplied by a normal desktop.

Successful PNGs are also copied to `media/` at the current working directory using stable names such as `dakkar-grid.png`. Run the command from the repository root to refresh the README images. Matching images are replaced; unrelated files and images for failed or unselected scenes are preserved. Only PNGs are copied to `media/`; the gallery, manifest and log remain at the capture output directory.

List scenes or capture a selected subset:

```Bash
/usr/bin/python3 tools/capture_screenshots.py --list-scenes
/usr/bin/python3 tools/capture_screenshots.py --scenes=grid,directory-menu,rename-slugs --output=/tmp/dakkar-selected-screenshots
```

An existing output path is refused. Interface waits have a configurable deadline, `--timeout=30`, and incomplete collections return a non-zero exit status. A kernel or security policy which prevents Bubblewrap user namespaces must be configured to permit the runner before capture can proceed. The script does not install, commit, push or publish anything. Generated collections can be reviewed locally or retained as CI artefacts. Temporary source copies, demonstration files, settings and thumbnail caches are discarded when the run ends.

## Setup

```Bash
sudo apt install            \
    desktop-file-utils      \
    gir1.2-gtk-4.0          \
    gir1.2-gdkpixbuf-2.0    \
    gir1.2-gnomedesktop-4.0 \
    python3-docopt          \
    python3-gi              \
    python3-setuptools      \
    python3-venv            \
    python3-wheel
```

Optional: Tracker accelerates indexed filename searches. File Roller provides archive creation, extraction and encrypted archives and passcode prompts. GStreamer metadata bindings add audio and video properties.

```Bash
sudo apt install                \
    file-roller                 \
    gir1.2-gstreamer-1.0        \
    gir1.2-gst-plugins-base-1.0 \
    gir1.2-tracker-3.0
```

### Recommended setup

From a source checkout, perform a user installation.

```Bash
./install.sh --user
```

Alternatively, perform a system-wide installation.

```Bash
sudo ./install.sh --system
```

Dependencies are checked, a virtual environment with access to GNOME bindings is created, and the programme is installed without downloading packages. Launcher, desktop entry and icon are also installed. This method is recommended because `pip` does not place desktop integration files at the appropriate user or system locations.

### PyPI setup

The programme can be installed from PyPI. A virtual environment with access to system site packages is required so that PyGObject and GNOME bindings remain visible.

```Bash
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install dakkar
dakkar --version
```

This method does not install the desktop entry or application icon, and the distribution packages listed above are still required.

## Configuration

High-contrast borders are enabled by default (`--high-contrast`) and can be disabled (`--no-high-contrast`). A dark palette with blue selection colour is used by default; the GTK theme and colours can be inherited with `--system-theme`. Colour ranking is disabled by default and can be enabled with `--directory-tint`. Optional indexed filename search can be disabled with `--no-index`.

## Usage

|Cause                         |Effect                                                |
|------------------------------|------------------------------------------------------|
|`Ctrl+F`                      |Search filenames below the displayed directory        |
|`Ctrl+Shift+F`                |Search filenames below Home                           |
|Printable character input     |Search filenames using the selected scope             |
|`Escape` during search        |Clear the search and return to the directory view     |
|`Ctrl+L`                      |Focus the editable location field                     |
|`Alt+Left` / `Alt+Right`      |Navigate back or forward                              |
|Back / Forward keys           |Navigate back or forward                              |
|Mouse buttons 8 / 9           |Navigate back or forward                              |
|Middle mouse button           |Open a directory or place in a new tab, or open a file|
|Drag / `Ctrl`+drag            |Move items to the destination / copy them instead     |
|`Alt+Up` / `Alt+Home`         |Open the parent directory or Home                     |
|`Ctrl+1` / `Ctrl+2` / `Ctrl+3`|Use list, grid or expandable list view                |
|`Ctrl+H`                      |Show or hide hidden files                             |
|`Ctrl+T` / `Ctrl+W`           |Open or close a tab                                   |
|`Ctrl+Shift+T`                |Restore the most recently closed tab                  |
|`F9`                          |Show or hide `Places`                                 |
|`Ctrl+Shift+O`                |Show or hide file operations                          |
|`Ctrl+N`                      |Open another window                                   |
|`Ctrl+Shift+N`                |Create a directory                                    |
|`F2`                          |Rename the selected item                              |
|`Ctrl+C`, `Ctrl+X`, `Ctrl+V`  |Copy, cut and paste                                   |
|`Ctrl+D`                      |Duplicate selected items                              |
|`Ctrl+Z` / `Ctrl+Shift+Z`     |Undo or redo a safe session operation                 |
|`Delete` / `Shift+Delete`     |Move to Trash or permanently delete                   |
|`Alt+Return`                  |Show properties                                       |
|`Ctrl+.`                      |Open the displayed local directory in a terminal      |
|`F5` or `Ctrl+R`              |Refresh                                               |
|`F1`                          |Show keyboard shortcuts                               |

## Behaviour

### Places, paths and tabs

GTK bookmark files are read from the GTK 4 and GTK 3 configuration directories. A place can be opened in a new tab with the middle mouse button. The place context menu provides `Open in new tab` and `Open in new pane` when available, `Open in new window` and `Open in terminal`. The button beside the `Places` heading hides the panel; `F9` and `Show or hide Places` restore the previous panel width. Right-clicking a breadcrumb path button provides the same directory actions for that path component. A middle click opens that directory in a focused new tab at the active pane, preserving the original tab. A normal selection navigates the current tab. Breadcrumb tooltips show the full path and mouse actions.

Two tabbed panes can be displayed side by side. `Open in new pane` creates a second notebook at the right and transfers focus without moving existing tabs. New tabs and window-level navigation target the focused pane. Closing the final pane tab collapses the split. Tab labels use end ellipsisation when space is insufficient, and hovering reveals the full directory name. A tab context menu provides `Duplicate tab`, `Open in new pane` when available, `Open in new window`, `Open in terminal`, `Copy location`, `Refresh` and `Close tab` for the targeted tab.

`Ctrl+Shift+T` restores tabs in most-recently-closed order, including navigation history, pane and tab position, view, ordering, hidden-file state, grid settings, filters and colour-ranking configuration.

### Search and views

Search is restricted to filenames. Printable character input at the directory view is forwarded to `Search filenames`, providing type-ahead search without interfering with editable controls. The first sorted match is selected automatically when results begin to appear; later asynchronous batches do not overwrite a subsequent selection. `Escape` clears the query and returns focus to the directory view. `Filters` restricts loaded items and search matches by MIME family and modified, accessed or created date. Changes are staged until `Apply` is selected; selecting elsewhere closes the panel without applying them. Filters are retained by each tab. Searches can be saved and reopened through `Saved`. Direct global search is restricted to the home directory when the system index service is unavailable.

`Expandable list view` presents native disclosure controls beside directories. Expanding a row loads its immediate children asynchronously, and nested directories may be expanded to arbitrary depth. Several branches can load concurrently and each branch is monitored for external changes. Sorting, filters, selection status, context menus, drag-and-drop and file operations apply to nested rows. Expanded URIs are restored across refreshes and filter changes. Search results remain a flat list until the query is cleared.

Root directory loading enumerates and orders entries in a worker before delivering small, ordered batches to GTK. The initial listing retains normal themed icons and file attributes used by operations and date filters. Explicit content-type and thumbnail queries are deferred until files become visible, although GIO may inspect content when selecting a themed icon. Type sorting and MIME filters request inspected content types during enumeration; launching a file also resolves its content type before an application is chosen. The initial enumeration must finish before the first ordered batch is displayed, so a slow filesystem can still delay the first view. Directory counts and thumbnails do not delay the initial listing. Tint updates are combined rather than recalculated for every arriving batch.

Grid tiles reserve space for the icon, two filename lines and one count line. Tile width follows the icon size with a 96-pixel minimum for readable names. `Grid padding` controls the outer margin and `Item spacing` controls the gaps between tiles; no fixed tile padding is added. Counts and thumbnails fill their allocated areas without changing tile dimensions. `Show full item names` retains unrestricted filename wrapping, with text heights cached for the current width, font and scale. Refreshes, sorting and model changes preserve the top visible item and its pixel offset where that item remains available; mouse and keyboard navigation take precedence over position restoration.

File-monitor and completed-operation updates add, replace or remove only affected items in root and expanded views. Manual refresh preserves the displayed model while a background snapshot is reconciled. Each tab retains at most ten recent directory snapshots containing at most 50,000 entries in total. Text measurement caches retain at most 2,048 entries. Both caches are memory-only, expire after two minutes, are checked for expired records every 30 seconds and are cleared when the tab closes. Thumbnail requests belong to visible cells, discard obsolete callbacks after scrolling or navigation, and use a bounded in-memory texture cache. The desktop thumbnail service also uses its existing disk cache; the listing and measurement caches add no disk records.

Newly-opened directories start at the top of each view. Scrolling during loading is preserved as the remaining batches arrive. Returning directly to a parent with `Back` selects and scrolls to the directory which has just been left after the parent has loaded, unless scrolling has already been requested.

### File operations

Selected files can be dragged between directories or exchanged with applications supporting the GTK file-list transfer type. Dropping over a directory targets that directory; dropping over the view background targets the displayed location. Move is preferred, while holding `Ctrl` requests Copy. Drag operations use the same recursive merge and conflict handling as clipboard operations.

`Paste`, drag-and-drop, `Copy to…` and `Move to…` share recursive conflict handling. Same-named directories may be merged or skipped. A merge descends into both trees and asks separately about nested conflicts. File conflicts show source and destination sizes and modification times and provide `Cancel`, `Replace`, `Skip` and a selectable destination name. Decisions may be applied to subsequent applicable conflicts. A skipped file remains at the destination during a copy and at the source during a move. `Duplicate` creates names such as `file (copy)`.

The directory-view context menu is adapted to its target and selection. Directory-only actions are omitted for files. `Copy name` copies each selected stored filename or directory name, while `Copy path` copies each complete native path, or the URI of a non-local item; multiple values are separated by line breaks. `Open` groups selected files by their default application and launches each application once with its complete group. `Open with…` lists applications advertised for every selected content type and passes the complete selection in one launch. A middle click opens a directory in a focused new tab or performs the normal `Open` action for a file. Filename-search results also provide `Open item location` variants which reveal the original result at its parent directory.

A local executable file provides `Run as program in background` and `Run as program in terminal` directly from the context menu. Background execution has no visible terminal and discards program output; terminal execution opens the default terminal for interaction and output. Both modes use the executable parent directory as the working directory. The terminal is launched with the desktop startup-notification context and originating input timestamp so that focus can be transferred without minimising.

The main and background menus provide `New directory…` and `New file…`; the editable defaults are `directory` and `file`. Both creation dialogues provide `Generate UUID4T8 (lowercase)` (`Alt+L`) and `Generate UUID4T8 (uppercase)` (`Alt+U`) to replace the name with the first eight characters of a freshly generated UUID4, with at least one letter. `Generate UTC timestamp` (`Alt+T`) fills the name with the current UTC date and time to the minute, such as `2026-11-27T1548Z`. Each selection generates a value when requested; timestamp values remain the same within a minute. Generated names can be edited before creation is confirmed. A newly created directory is selected after the refreshed view has loaded it. `Open in terminal` targets a selected directory or the displayed directory when requested from the view background. `Paste` is shown in context menus only when the clipboard contains files.

Archive actions are provided by the item context menu. The selected format is conveyed to File Roller by the filename suffix, and File Roller handles password dialogues for encrypted archives.

Undo and redo are session-only and safely reverse rename, creation of an empty directory, and creation of an empty file. Copy, move, drag-and-drop transfer, duplication, empty-file restoration, Trash, permanent deletion and externally handled archive operations install an undo barrier. Requesting `Undo` after one of those operations displays a dialogue explaining that it cannot be undone safely. Older history is discarded so that an inverse is not applied out of chronological order.

`Rename files…` at a directory context menu reviews immediate regular files at the selected local directory; the directory-background menu targets the displayed directory. The fixed directory path is shown. Directories, symbolic links and special files are excluded. `Include hidden files` is disabled initially; hidden names include dot-prefixed names and backup names ending in `~`. Search and view filters do not restrict the review.

Choose `Append UUID4T8` or `Replace basename with UUID4T8`, and `Lowercase` or `Uppercase`. Each generated identifier has eight hexadecimal characters and at least one letter. The final extension and leading dots are preserved.

|Original name   |Append UUID4T8           |Replace basename|
|----------------|-------------------------|----------------|
|`report.pdf`    |`report_a3f719bc.pdf`    |`a3f719bc.pdf`  |
|`README`        |`README_b8d204ea`        |`b8d204ea`      |
|`archive.tar.gz`|`archive.tar_c91e4b07.gz`|`c91e4b07.gz`   |
|`.env`          |`.env_a3f719bc`          |`.a3f719bc`     |

`Slugify filenames` applies the SlugifyGUI2 filename rules to each basename: Unicode text is normalised to ASCII, accents and punctuation are removed, case is preserved and whitespace becomes underscores. `Slugify filenames (URL style)` lowercases the basename and collapses whitespace and hyphen runs to single hyphens; existing underscores are retained. Both styles preserve leading dots and the final extension exactly, including its letter case. For example, `Café report (final).PDF` becomes `Cafe_report_final.PDF` or `cafe-report-final.PDF`. Dots within the basename are removed, so `archive copy.tar.gz` becomes `archive_copytar.gz` in filename style. Characters without an ASCII representation are discarded, following SlugifyGUI2. Slug conversion is built into Dakkar and does not require the standalone application.

Unchanged slug names are omitted from the preview. Empty basenames, occupied target names and all members of a group producing the same target name are reported as preview issues and excluded from the rename selection. Collisions are checked without distinguishing letter case; no numbering or random suffix is added to a conflicting slug.

Select `Preview names` to inspect current and proposed names. Reviewed files start selected and can be deselected individually or through `Select all` and `Deselect all`. Names remain fixed until another preview is requested. `Regenerate IDs` generates another UUID4T8 preview; `Letter case` and `Regenerate IDs` are disabled for slug operations. Changing operation, letter case or hidden-file settings requires another preview. `Rename selected files` applies exactly the reviewed names. Preview issues and renamed, skipped and failed counts are reported with details.

Target names are checked against existing directory entries and other proposed names. The filesystem rename operation also refuses to overwrite an entry created after preview, including a dangling symbolic link. Changed or missing source files and changed directories are skipped. Unsupported filesystems are reported without falling back to an overwriting rename. File identity, metadata and directory identity are rechecked before each rename; concurrent source replacement between the final check and rename cannot be excluded. Avoid modifying the target directory during a batch.

Progress and cancellation are available through the review and operation panel. `Stop` or closing an active review cancels remaining work. Completed renames, including a partial batch, form one session undo action (`Ctrl+Z`); redo uses the same reviewed names (`Ctrl+Shift+Z`). Undo and redo check all pending source files and destination names before beginning, and never overwrite occupied names. If cancellation or a later conflict interrupts undo or redo, completed changes are retained and the remaining changes can be retried. Undo and redo are unavailable while file operations are running.

`Find duplicate copies…` identifies redundant, identical copies at the same directory so that selected copies can be moved to the system Trash while one file is retained. This is useful after repeated downloads or file-copy operations have produced files such as `report.pdf`, `report (1).pdf` and `report (copy).pdf`. Each proposed copy is checked against the retained file before removal.

Open `Find duplicate copies…` from the main menu to review the displayed local directory. The directory-background context menu targets the displayed directory, and a single-directory context menu targets that directory. The full target path is shown. `Include subdirectories` and `Include hidden files` are disabled initially; dot-prefixed names and backup names ending in `~` are treated as hidden. `Exclude directories` accepts comma-separated directory names or relative wildcard patterns. Scanning is independent of filename searches and view filters, and comparisons remain within each individual directory. Trash storage, symbolic links, special files and files with multiple hard links are excluded.

Potential copies are identified by filename suffixes before their contents and metadata are compared. Recognised suffixes include `(1)` through `(999)`, with or without a preceding space, and Dakkar suffixes `(copy)` and `(copy 1)` through `(copy 9999)`, including repeated suffixes and compound extensions. Files must have identical contents, permissions, ownership and extended attributes, including ACLs where exposed as attributes. Timestamps are ignored when determining equivalence but checked for changes during inspection. Within each matching group, an unnumbered name is retained when available; otherwise the lowest sequence of copy numbers is retained, with filename order breaking ties. Files with different contents or metadata are retained separately.

Select `Scan` to inspect files using a cancellable background worker. The review groups proposed copies under a retained file; copies can be deselected, but retained files cannot be selected for removal. Scan issues are reported with paths and reasons, and cancelled scan results cannot be moved. `Move selected copies to Trash` rechecks each reviewed file version, metadata and complete contents before moving it. Changed or inaccessible files are skipped, and moved, skipped and failed counts are reported separately. A partially completed operation still updates affected views and installs an undo barrier. Recovery is through the system Trash, not Dakkar `Undo`. The displayed `selected file size` is not reclaimed storage: moving files to Trash does not normally free space. Comparison and the subsequent path-based Trash operation cannot be made atomic; avoid modifying the reviewed files while cleanup is running.

`Restore empty files…` replaces zero-byte files with non-empty files of the same name from a chosen source directory. This is useful when an interrupted or failed transfer has left the expected filenames at the destination but no file contents. For example, an empty `exports/photo.jpg` can be restored by copying a non-empty `photo.jpg` from a backup directory after the proposed source has been reviewed.

Open `Restore empty files…` from the main menu to review the displayed local directory. Directory-background and single-directory context menus provide the same action for their target directory. The fixed `Empty-file directory` identifies where empty files are sought; `Include empty-file subdirectories` is enabled initially. Specify the separate `Source directory` using an absolute local path or `Browse…` to choose where non-empty replacement files are sought. The source field initially contains the empty-file directory and can be changed to another location. Source searching always includes subdirectories, independently of the empty-file subdirectory setting. Replacement sources come only from the specified source directory and its subdirectories.

`Include hidden files` is disabled initially. Hidden-file rules and `Exclude directories` patterns follow the duplicate review and apply to both searches; relative exclusion patterns are interpreted against each respective directory. Trash storage, symbolic links, special files and files with multiple hard links are excluded. Scanning is independent of filename searches and view filters; exact, case-sensitive filenames are matched between the two searches.

Select `Scan` to list zero-byte files and non-empty replacement candidates. Full source paths, sizes and modification times are shown. Every destination starts deselected; `Select files with one match` selects unambiguous matches for review. Several matches require an explicit source choice before the destination can be selected. Files without matches remain visible but cannot be selected. Empty files may be intentional, and matching filenames do not establish that source contents are correct. Changing the source directory or other scope settings requires another scan; cancelled scan results cannot be applied.

`Restore selected files` runs through the file-operation service with progress and cancellation. Each source is copied to a temporary file beside the destination and flushed before atomic replacement. Source contents are retained, and source permissions and timestamps are copied. File versions and parent-directory identities are rechecked before committing; changed files are skipped, and copy failures leave the empty destination intact. Cancellation removes the current unfinished copy and retains completed replacements. Restored, skipped and failed counts are reported with details; affected directory, search and loaded expandable views are updated across panes. Any successful replacement installs an undo barrier: restoration cannot be undone through Dakkar.

Ensure intended destination volumes are mounted before scanning. A missing mount cannot reliably be distinguished from an ordinary directory. Detected changes to the destination directory or filesystem prevent that replacement. Concurrent writes between final validation and atomic replacement cannot be excluded; avoid modifying reviewed files while restoration is running.

### Metadata and status

The file-operations button at the right-hand end of each tab status line shows an animated indicator while operations are active or queued. Select the button, or use `Ctrl+Shift+O`, to expand operation details above the status line. The file view resizes without an overlay, and selection and free-space information remain available. Tabs and panes share the window operation state; each panel can be opened or collapsed independently.

The panel shows the current operation, destination, progress and queued-operation count. Copies, duplicates and moves that transfer data report transferred bytes, percentage and, once available, speed and estimated remaining time for the current file. These estimates apply to that file, not the entire directory or batch. Preparation uses an indeterminate progress bar. `Cancel` stops the displayed operation while queued operations remain scheduled; the main-menu `Cancel file operation` action cancels all outstanding operations. Closing the panel does not cancel an operation. The latest completion, cancellation or failure result remains available until `Clear` is selected or another operation is submitted. With no activity or retained result, the panel shows `No file operations in progress`.

Mounted volumes are shown in `Places` with eject and unmount controls. Filesystem type, capacity and free space are reported asynchronously by the status line when supplied by the location.

When items are selected, the status line immediately reports their count and the known size of selected files. If directories remain selected briefly, recursive logical size is calculated by a cancellable background worker and progress is reported until the combined total is available. The delay avoids starting a traversal on the first click of a double-click. Unselected directories are not inspected by the selection-size worker, symbolic links are not followed, and changed selection cancels superseded work. Unreadable directory contents are identified beside the partial total.

Direct directory item counts are calculated away from the GTK thread and shown in all three views without collecting recursive sizes or modification times. Their calculation is deferred briefly after a directory has been enumerated and is restricted to directory items which have become visible, so that unseen directories do not compete with the initial view. Results are delivered to the interface in bounded batches without replacing model items. Recursive inspection starts promptly only while `Size` or `Deep directory modification` is selected for sorting, or while an enabled colour-ranking channel requests either measure. Inspection is cancelled when no active selection requires it. Collected metadata is reused when order is reversed or the requested recursive measure changes, including for loaded expandable branches.

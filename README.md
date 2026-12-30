# vdiff and vmerge

Compare files in a terminal or assemble a merge by toggling individual changed lines.

Install either command with Homebrew.

```sh
brew install debonet/tap/vdiff
brew install debonet/tap/vmerge
```

After installation, run `man vdiff` or `man vmerge` for the full command reference.

From a source checkout, run the commands directly.

```sh
./vdiff old.txt new.txt [other.txt ...]
./vmerge old.txt new.txt [other.txt ...] > merged.txt
```

In `vdiff`, the first file is marked and the second is selected. With two files, keyboard focus starts in the lower panel. Tab switches panels.

| Key | File list | Comparison |
| --- | --- | --- |
| Up / Down | Select a file | Scroll |
| Left / Right | Select a file | Move between diff sections |
| Page Up / Page Down | | Scroll a page |
| Space | Mark the selected file | Fold or expand a section |
| Enter | Close `vdiff` | Fold or expand a section |

Press `m` to mark from the file list, `o` to open the selected file, or `q` or Esc to quit.

In `vmerge`, the live merge starts as the first file and the change file starts as the second. The left gutter numbers the live merge and the right gutter numbers the change file. Press `#` to hide or show both gutters. Up and Down move through lines in the lower pane. Press Space to add or remove the active line immediately.

| Color | Checkmark | Line membership |
| --- | --- | --- |
| Terminal default | ✓ | Both files |
| `vdiff` removal colors on the checkmark and numbers, terminal-default text | ✓ | Live merge only |
| `vdiff` addition colors | Blank | Change file only |

Blue summaries show the ranges and count for runs of five or more added, removed, or shared lines. Click a line to toggle it. Click a blue summary or press Space on it to toggle the whole run. Use Left and Right to jump between summaries, and Enter to expand or collapse one.

Press Ctrl-Z or `u` to reverse the last line or group toggle. Undo history lasts for the session, including across file selections.

Removing a merge-only line makes it disappear. To recover it, use Tab to switch to the file list and select an input that contains it. Every file selection compares with the current merge.

Press `m` to write the merge to stdout, `o` to open a snapshot in the associated application, or `p` to toggle a plain preview in the lower panel. Press `q` or Esc to cancel. Choose a destination distinct from your inputs when redirecting stdout.

The tools use Python 3.10 or later and a terminal with curses support. `vdiff` supports native image comparisons on macOS. `vmerge` accepts UTF-8 text files up to 2,000,000 bytes each.

For development, install `pytest` and `pytest-cov` in your Python environment. Run `make test`, `make spec-coverage`, and `make validate` from the project root.

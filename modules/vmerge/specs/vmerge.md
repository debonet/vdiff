# vmerge

Statement ids: complete

Build a live merge by including or excluding lines against the selected file.

## Live merge

* {#s-vr3101 <m-vr3002} The merge starts with the exact contents of the first file and compares them with the second file. Every line from the first file starts checked.
* {#s-vr3102 <m-vr3002,arch} Line toggles are available at launch. Keyboard focus starts on the first available row in the lower panel.
* {#s-vr4201 <m-vr4200,m-vr3002} A line in both the live merge and the change file is checked and uses the terminal's default text and background colors.
* {#s-vr9303 <m-vr4200,m-vr3002,m-vr9302} A line present only in the live merge is checked. The inclusion and visible number columns use `vdiff` removal colors. The line text, including wrapped continuations, uses the terminal-default colors of common lines.
* {#s-vr4203 <m-vr4200,m-vr3002} A line present only in the change file is unchecked and uses the same addition colors as `vdiff`.
* {#s-vr4204 <m-vr3002,m-vr4200} Space toggles the active logical line in the live merge. Adding a change-file-only line gives it the checked common-line style. Removing a common line gives it the unchecked addition style.
* {#s-vr3107 <m-vr3002} Removing a red line makes it disappear. Selecting a file that contains the removed line makes it available to add as a green line if it is still absent from the merge.
* {#s-vr3108 <m-vr3002,m-vm1001} Selecting another input changes the comparison file while preserving the current merge contents.
* {#s-vr7801 <m-vr7800,m-vr6500} Each maximal run of at least five consecutive lines with the same membership has one blue summary above it. Shorter runs display as individual lines.
* {#s-vr9401 <m-vr6500,m-vr8904,m-vr9400} A blue summary shows the run's checkmark and labels its count as removed lines, added lines, or shared lines. With numbers enabled, each gutter shows the inclusive range for its side or a blank field if the run is absent there.
* {#s-vr9403 <m-vr9402} Blue `vmerge` summaries use dark text on bright blue in dark mode and white text on dark blue in light mode. The same foreground applies to the checkmark, numbers, and summary text.
* {#s-vr6503 <m-vr6500} Clicking a blue summary, or pressing Space on it, toggles all lines in that run. Including an added run keeps every line's original content. Excluding a run removes its members from the merge.
* {#s-vr6504 <m-vr6500} Summaries are recalculated from current membership after every individual or group toggle. Adjacent runs with the same membership coalesce, and counts and ranges describe the resulting run.
* {#s-vr6505 <m-vr6500,m-vr4200,arch} Runs start expanded. Up and Down traverse displayed rows and Page Up and Page Down move a panel at a time. Left and Right navigate blue summaries. Enter on a summary toggles its fold.
* {#s-vr6506 <m-vr6500} Clicking a comparison line has the same effect as pressing Space on it, including from a wrapped display row.
* {#s-vr8901 <m-vr5300,m-vr8900} With numbers enabled, regular rows and blue summaries share two right-aligned gutters for the live merge and selected file. The gutters accommodate the summary ranges and keep subsequent text aligned across both row types. Each side's gutter is blank for a line absent on that side.
* {#s-vr5302 <m-vr5300,m-vr3002} The gutters reflect each line's current position in its file after toggles and file selection. Folding a section preserves the displayed line numbers of later lines.
* {#s-vr5303 <m-vr5300,arch} A wrapped line displays its numbers on its first display row.
* {#s-vr8903 <m-vr8904,arch} Number gutters start visible. Pressing `#` toggles both gutters for regular rows and blue summaries, reclaiming their width when hidden and preserving the merge and focused logical row.
* {#s-vr9301 <m-vr8907,m-vr9300} Regular rows and blue summaries share a three-cell inclusion column. Checked entries show ` ✓ `, and unchecked entries show three blank cells.
* {#s-vr5401 <m-vr5400} The comparison panel title reads `Merge <- <filename>` with the selected input's filename.

## Result

* {#s-vd1005 <m-vm1001} `vmerge` writes the accepted result to stdout with terminal interaction on the controlling terminal, including when stdout is redirected.
* {#s-vd1006 <arch} Pressing `q` or Esc before accepting a merge cancels it without emitting any content.
* {#s-vr8906 <m-vr8905} The `vmerge` footer omits a quit shortcut hint.
* {#s-vr9101 <m-vr9100,arch} The `vmerge` footer lists shortcuts for the current view in columns. Each column right-aligns keys, uses ` - ` as the separator, and left-aligns actions. The `ctrl-z - undo` shortcut appears in comparison and preview.
* {#s-vr9202 <m-vr9200,arch} The shortcut footer uses more columns and fewer rows as the terminal widens. It shows all current shortcuts whenever they fit within the available footer space.
* {#s-vr9203 <m-vr9201} The shortcut footer labels the number-gutter toggle `# - line nums`.
* {#s-vr9205 <m-vr9204} The `vmerge` footer omits the standalone Undo button.
* {#s-vr9209 <m-vr9208} The comparison footer labels the Left and Right shortcuts `←/→ - goto section`.
* {#s-vr4208 <m-vr4200} Pressing `m` accepts the current merge.
* {#s-vr4209 <m-vr4200} Pressing `o` opens a snapshot of the current merged bytes in the application associated with the original first file's type.
* {#s-vr4210 <m-vr4200,arch} Pressing `p` switches to a plain, scrollable view of the current merge contents. Pressing `p` again returns to the comparison with the same merge choices and comparison position.
* {#s-vr7601 <m-vr7600} While showing the merged-file preview, the lower panel title reads `preview of merged file`.
* {#s-vr9206 <m-vr7700,m-vr9100,m-vr9204,arch} Pressing Ctrl-Z or `u` reverses the most recent merge edit. An individual toggle or a group toggle counts as one edit.
* {#s-vr7702 <m-vr7700,arch} Undo restores the exact previous merge bytes across change-file selections, while keeping the current change file and preview mode. Navigation, folding, and preview transitions add no undo entries.
* {#s-vr7703 <m-vr7700} The undo history lasts for the merge session with no fixed entry limit. Its retained payload grows with the affected text and the number of edits.
* {#s-vm1107 <m-vm1001,arch} The merge emits common and included lines in diff order, preserves the selected lines' original bytes, and inserts a line break if a previously unterminated line is followed by another output line.
* {#s-vm1108 <arch} The merge edits UTF-8 text and rejects binary inputs and inputs larger than 2,000,000 bytes with a diagnostic before opening the picker.

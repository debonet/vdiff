# vdiff

Statement ids: complete

Browse the reference picker’s file comparisons.

* {#s-vx1004 <m-vd1001} `vdiff` leaves the inputs intact and produces no file data.
* {#s-vx1101 <m-vd1001,m-vm1001} At startup the first file is marked and the second is selected.
* {#s-vx1102 <m-vd1001} With two inputs the lower panel starts with keyboard focus, and with more inputs the upper list starts with keyboard focus.
* {#s-vx1104 <m-vd1001} In the upper panel the arrows select the previous or next file within the list, and Space or `m` marks the selected file when marking is available.
* {#s-vx1106 <m-vd1001} When the selected file is also the marked file, the lower panel previews that file. Otherwise the lower panel compares from the marked file to the selected file.
* {#s-vx9501 <m-vx9500} `vdiff` identifies added and removed text rows through their colors. The displayed row text starts with the file's own content without synthetic `+` or `-` markers.
* {#s-vx1108 <m-vd1001} Change hunks start expanded and gaps of unchanged text start collapsed. Left and Right move between the headers and Space or Enter toggles the active section in compare mode.
* {#s-vx1109 <m-vd1001} Long text lines wrap. Up and Down scroll by one displayed row and Page Up and Page Down scroll by one panel in compare mode.
* {#s-vx1114 <m-vd1001,arch} Enter in the `vdiff` file list, or `q` or Esc in either panel, closes the viewer.

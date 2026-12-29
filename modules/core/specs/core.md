# Core

Statement ids: complete

Provide shared file, text comparison, and terminal services to both commands.

## Command-line and terminal services

* {#s-vd1008 <m-vd1001,m-vm1001} Both commands require at least two readable regular files and list them in argument order.
* {#s-vd1002 <arch} Either command reports missing or unsuitable inputs on stderr and exits unsuccessfully before opening the picker.
* {#s-vd1003 <arch} Either command supports `--help` and accepts leading-dash filenames after `--`.
* {#s-vd1007 <arch} When there is no usable terminal, either command exits unsuccessfully with a diagnostic.
* {#s-vc3001 <m-vm1001} Terminal interaction is routed to the terminal when stdout is redirected.
* {#s-vx1103 <m-vd1001} Tab switches keyboard focus between the panels, with the active panel indicated by a heavier frame.
* {#s-vx1105 <m-vd1001} The upper panel highlights the selected filename in blue and indicates the marked filename with an orange arrow on terminals that support color.
* {#s-vc4202 <m-vd1001} The shared selected-file action opens the selected file in its associated application.
* {#s-vc7601 <m-vr4200,m-vr7600} A plain preview renders terminal-default text inside the framed lower panel and keeps the file-list panel visible.
* {#s-vc7705 <m-vr6500,m-vr7700} A terminal view that handles comparison-row clicks receives the displayed row addressed by a left mouse click, using the viewport's scroll position. Row dispatch is confined to visible comparison rows.
* {#s-vc7704 <m-vr7700} A terminal view can place an action button in the footer. A left click on the visible button dispatches its assigned key in comparison and preview layouts.
* {#s-vc9101 <m-vr9100,arch} A terminal view can supply preformatted shortcut rows to the footer. The renderer reserves their space below the lower panel, keeps the footer button clickable, and renders status messages when supplied.
* {#s-vc9207 <m-vr9200,m-vr9204,arch} When a view supplies shortcut rows and has no footer button or status message to display, the shortcut rows use the bottom terminal line.
* {#s-vc9102 <m-vr9100,arch} A terminal view can receive Ctrl-Z as a key without suspending the process. In that view, other terminal signal keys retain their behavior and the terminal suspend binding is restored on exit.

## File services and comparison

* {#s-vx1107 <m-vd1001} The text comparison displays a unified diff with separate old and new line-number gutters, pink removed lines, green added lines, and stronger accents for paired word changes.
* {#s-vx1110 <m-vd1001} Text file comparisons cover up to 2,000,000 bytes per input and report files over that limit.
* {#s-vx1111 <m-vd1001} Binary previews show the selected byte count, the marked byte count when comparing, and the signed difference in size.
* {#s-vx1112 <m-vd1001} On macOS, supported images preview in the lower panel. Two images compare at a common fit scale, with Up and Down adjusting the difference scale and Left or Right switching between signed and absolute differences.
* {#s-vc3002 <m-vr3002,m-vd1001} The shared text alignment yields ordered pairs of original LF-delimited line bytes. Each pair is an equal line from both inputs or a single line from one input with the other side absent.
* {#s-vc3003 <m-vd1001} The shared unified text comparison groups nearby changes in hunks and separates distant hunks with expandable unchanged ranges.
* {#s-vc9404 <m-vr9402,arch} The terminal palette provides blue summary and summary-gutter colors with dark foregrounds on bright backgrounds in dark mode and white foregrounds on dark backgrounds in light mode. The palette supports these roles in truecolor and approximates them in indexed color.
* {#s-vc3004 <m-vd1001,m-vr3002} The shared renderer wraps long text by display width and preserves the styling and row identity of the wrapped line.

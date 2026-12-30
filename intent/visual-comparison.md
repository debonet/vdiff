# Visual comparison and merge

{#m-vd1001} Then look at ../@saferm  we're going to make a simpler program called vdiff that just uses the saferemove conflict disambiguation interface.

usage `vdiff <file1> <file2> [<fileN>]*`

Initially file1 is marked and file2 is focused. If only two files are provided, start the focus in the lower panel.

The rest is the same.

{#m-vm1001} Then we're going to make a `vmerge` program, that for every difference allows you to pick which version to keep in the result, which goes to stdout.

usage `vmerge <file1> <file2> [<fileN>]* > merged_file`

Here we will need to be able to pick which lines to keep and which to turn off, by default we'll keep everything in marked, and exclude changes in focused. But then you can toggle each of those lines to create a new file.

Here, once you being editing, there is no marked file as the base for the diff now becomes your live file, so if you focus on a new file, it shows the diffs to the current merge you're creating.

{#m-vr3002} First there is no "editing mode" You're always merging ("editing" as you called it).

Initially the merged file (what vdiff calls the marked file) starts as file1

Initially the change file (what vidiff calls the focued file) starts as file2

The display below should show black lines where the merge-file and the changed-file are the same. Black lines are in the merged file, so they are always checked.

Red lines show lines that were in the merge file that are not in the changed file. Red lines are always checked, because they are in the merged file.

Green lines show lines that are in the changed file but not in the merged file. Green lines are always unchecked, because they are not in the merged file.

For clarity, initially all the lines in the original file1 should begin checked, some black some red.

When you press the spacebar on a line its checkmark state changes and its color changes:
* If it is checked then it is in the merged file. If it is also in the changed file then the line is black. If it is not in the changed file then it is red.
* If it is unchecked then it is not in the merged file. If it is also not in the changed file, then the line disappears. If it is in the changed file, then the line is green. (you can recover removed lines by making the change file whatever file originally had that line)

{#m-vr4200} The functionality is mostly right but the appearance has now completely changed. Go back to the colorscheme used by vdiff. Also readd the blue collapse lines.

Change "s" save to "m" merge
The "o" command should open the merged file not the focused file
Add a "p" preview command which removes all the diff/merge stuff and just shows the merged file.

{#m-vr5300} No. Put the line numbers back like in the vdiff view

{#m-vr5400} At the top instead of:

` Merge → #2 `

it should say:

` Merge <- <filename> `  (notice the filename is used and the arrow is flipped)

{#m-vr6500} The blue lines are spastic. Instead of the diff information, which is hard for humans to read, just group runs of 3 or more reds, greens and blacks. E.g.:
```
BLACK:[x] 1  1    line in both files
BLACK:[x] 2  2    line in both files
BLUE: [x] 3-6     4 removed lines
RED:  [x] 3       line removed in changed file
RED:  [x] 4       line removed in changed file
RED:  [x] 5       line removed in changed file
RED:  [x] 6       line removed in changed file
BLUE: [ ]    3-5  3 added lines
GREEN:[ ]    3    line added in changed file
GREEN:[ ]    4    line added in changed file
GREEN:[ ]    5    line added in changed file
BLACK:[x]  7 6    line in both files
GREEN:[ ]    7    line added in changed file
RED:  [x] 8       line removed in changed file
```

Obviously don't write the color prefix. That's for you to understand.

So clicking a line will change the blue lines

Clicking on a blue line should toggle the whole group to which it refers, e.g.: clicking the blue here toggles all 3 greens to black:

```
BLUE: [ ]    3-5  3 added lines
GREEN:[ ]    3    line added in changed file
GREEN:[ ]    4    line added in changed file
GREEN:[ ]    5    line added in changed file
BLACK:[x]  7 6    line in both files
```

And it becomes:

```
BLUE: [x]  7-11  3-5    3 added lines
BLACK:[x]  8       3    line added in changed file <--- this line is now in both files but its content doesn't change!
BLACK:[x]  9       4    line added in changed file <--- this line is now in both files but its content doesn't change!
BLACK:[x]  10      5    line added in changed file <--- this line is now in both files but its content doesn't change!
BLACK:[x]  11      6    line in both files
```

{#m-vr7600} The preview should appear inside the lower panel. Change the "merged <- <filename>" to "preview of merged file"

{#m-vr7700} We need an undo button. It should maintain a very long undo history.

{#m-vr7800} Blue bars should only appear for groups of 5 or more lines (not 3, as I'd originally indicated)

{#m-vr8900} the number columns should all line up, in both the regular rows and in the blue summary rows.

{#m-vr8904} The # key should toggle showing the number section.

{#m-vr8905} we don't need to show the 'q quit', but make sure both q and escape quit (I think they already do)

{#m-vr8907} Change [ ] to a blank and [x] to the glyph for a checkmark, so looking down the column you should see only checkmarks and blanks

{#m-vr9100} Fix the spacing of all of the commands, and put undo in there. Right justify the keys, left justify the action


`    <key> - <action>      `


Eg:
```
     m - merge         ^/v - change lines     space - toggle inclusion
ctrl-z - undo        enter - collapse         
```

{#m-vr9200} use more columns for the key instructions so that you can use fewer rows.

{#m-vr9201} Change '# - numbers' to '# - line nums'

{#m-vr9204} get rid of the [u undo] in the lower right

{#m-vr9208} > What does '<-/-> Jump Runs' mean? 

Ah you mean "<-/-> goto section"

{#m-vr9300} Make the checkmark column 3 spaces ' x ' (where x is a checkmark) to give it more heft

{#m-vr9302} Make red lines only be red at the checkmark and numbers, but not the text. The text should be the same color as a black row

{#m-vr9400} Change "# unchanged lines" to "# shared lines"

{#m-vr9402} Make the blue lines brigher blue and invert the font (in the dark mode case). In light mode do the reverse: darken it and use white font

{#m-vx9500} vdiff does not need the - and + at the start of the lines. That's redundant with the color.

{#m-vx9600} great. Commit, push, and deploy as debonet/tap/vdiff and /vmerge

{#m-vx9700} Add a full manpage for each, re-commit, push, deploy

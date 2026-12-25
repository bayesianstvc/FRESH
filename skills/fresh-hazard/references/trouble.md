# When something fails

First look: `fresh.ps1 wait -Out run -Seconds 1` gives `error` and the text of the page; `fresh.ps1 look` lists what the program shows now; `run/log.txt` has every step.

## Installing

| What you see | What it is | What to do |
|---|---|---|
| no installer found | not downloaded, or in another folder | ask where it is and give `-Installer "<path>"`; or the user downloads it from the release page |
| the installer is not the published file | the download was cut short (the name does not matter, a copy called "(1)" is fine) | download again; compare the size (830,562,469 bytes) |
| checksum not known | a release newer than this skill | put `SHA256SUMS.txt` of the same release beside the installer |
| installer ends with a code | a program of FRESH is still running, or a scanner stopped it | close FRESH; see "Scanners" |
| folder not accepted | FRESH needs a short path of English letters and digits | leave out `-InstallDir`, or give for example `D:\FRESH` |
| Windows shows "unknown publisher" when a person starts the installer | the installer carries no commercial signature | the checksum shows that it is the published file; the user decides |

## Scanners (antivirus)

A scanner may hold back a new program, or slow a run by reading every working file. Tell the user what happened and which two folders are concerned (the program folder, `C:\FRESH` by default, and `%LOCALAPPDATA%\FRESH\work`); the manual of FRESH, section 2, shows how they can exclude them. **It is their decision and their click.** Never change the settings of a scanner, and never switch it off.

## The driver

| Error | What to do |
|---|---|
| FRESH is running another analysis | wait for it (`look` shows it), or the user cancels it in the program |
| another job of this driver is running | `wait` for that one |
| FRESH refused the table: … | the reason stands there; correct the table, run `check` again |
| a list does not offer '…' | the column is not one of numbers for FRESH, or the name differs by a space; `check` names it |
| FRESH did not show … | the window was busy or something covered the page (a dialog of the program, an update of Windows). `look`; close the dialog; start the same job again |
| the list … stayed empty | the page of FRESH was still being drawn on a busy computer; start the same job again |
| FRESH did not save the results file | the run is kept by the program: start a job with the same tables again, or open it under **Runs / 运行记录** and press *Save all results* by hand. The disk may be full, or a scanner may hold the new file back |
| the dialog for a file did not accept … | the file is open elsewhere or on a drive that is not connected; copy it to a local folder |
| FRESH was closed while the analysis ran | start the job again; ask the user to leave the window open |
| the folder … holds files of something else | `-Out` names a folder with files of the user; give a new one |
| the saved results are not those of the job | FRESH lost a choice while its page was drawn anew; the driver noticed it. Start the same job again |
| These results do not belong to the present data | the table or the model was changed after the run. Put the files back, or start the job again |
| the recomputed prediction differs from that of FRESH (`score`) | the tables beside the hold-out job were changed after its run. Make the hold-out job again and run it into a new folder |
| nothing happens for minutes at "opening FRESH" | the first start after installing checks all files of the program; it can take a few minutes on a slow disk |
| access denied, or no controls at all | FRESH was started as administrator, or the assistant runs on another desktop (a service, a remote session that is closed). Start FRESH normally, from the same user's desktop |

To end a run on purpose: `fresh.ps1 stop -Out run`; the driver cancels it in the program and `wait` then says that it was cancelled.

The run belongs to the program. If the driver stops, the analysis goes on, and its result is under **Runs / 运行记录** of FRESH: open it there and save it by hand.

## The analysis

| What you see | What to do |
|---|---|
| "The model could not be fitted" | most often a factor with extreme values, or a response with very few events. Look at the ranges; try fewer factors; give very skewed factors as logarithms and say so |
| it takes long | the time grows with rows, factors and grid rows. `wait` says how many processors FRESH keeps busy and how loaded the computer is: with a high load and few processors for FRESH, other programs take the rest; ask the user whether they can be closed. Leave a run that computes alone. Fewer `threads` make it slower, not faster |
| the map is empty in places | the page counts the reasons: outside the area of the observations, missing factor values, years without observations |
| a prediction is absurdly high somewhere | a factor there lies outside the range of the observations (`cells_beyond_factor_range`). Correct the units, or leave these cells out of the story |
| all coefficients near zero, large residual | the factors do not explain this response at this scale. That is a result; say so, and think about better factors |

## Python

`fresh.ps1 python` uses a Python that has everything it needs, or sets one up in `%LOCALAPPDATA%\FRESH-assistant` (64 MB from python.org's package and PyPI or its mirrors, 151 MB with `-Maps`, every file checked against `scripts/wheels.txt`; where that fails but the computer has a Python, an environment with the same versions from PyPI); nothing else on the computer changes, and deleting that folder removes it. It names the log of its setup. For a computer without a connection, fetch the files listed in `scripts/wheels.txt` elsewhere, bring them along in one folder and give `-Packages <folder>`. Without any Python, an assistant can still write the CSV files with its own means: the rules are in `data.md` and `job-file.md`, and FRESH itself says what it refuses.

## Reporting

Problems of the program: https://github.com/bayesianstvc/FRESH/issues. Before opening an issue for the user, show them the text; do not attach their data.

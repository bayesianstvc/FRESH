# FRESH assistant driver (Windows PowerShell 5.1 or later, no other software needed).
# It finds, installs and operates the FRESH desktop program through the accessibility interface of Windows: controls
# are addressed by their identifiers, so no screenshots, no mouse and no keyboard are used and the language of the
# program or of Windows does not matter. ASCII only on purpose (Windows PowerShell reads scripts in the local code page).
#
#   fresh.ps1 status                                   what is installed, running and available on this computer (JSON)
#   fresh.ps1 install  [-Installer <exe>] -AcceptLicense     check the installer (SHA-256) and install it, silently
#   fresh.ps1 start    -Job <job.json> [-Out <folder>]        run a job in the background, return at once
#   fresh.ps1 wait     -Out <folder> [-Seconds 300]           wait for it; prints the state and the log since the last call
#   fresh.ps1 stop     -Out <folder>                          cancel the analysis of a job in the program
#   fresh.ps1 python   [-Maps] [-Packages <folder>]           a Python with what the data and report tools need (-Maps: also map layers;
#                                                              -Packages: from files brought along, for a computer without a connection)
#   fresh.ps1 look     [-Id <identifier>]                     the text and the controls the program shows now
#   fresh.ps1 close                                           close the program (refused while an analysis runs)
#
# A job file is described in references/job-file.md. Exit codes: 0 done, 1 error, 2 needs a person, 3 still running.
[CmdletBinding()]
param(
  [Parameter(Position = 0)][ValidateSet('status', 'install', 'start', 'run', 'wait', 'stop', 'look', 'close', 'python', 'python-setup')][string]$Command = 'status',
  [string]$Installer = '', [switch]$AcceptLicense, [string]$InstallDir = '', [switch]$DesktopIcon,
  [string]$Job = '', [string]$Out = '', [int]$Seconds = 300, [string]$Id = '', [switch]$Maps, [string]$Packages = ''
)
$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false } catch { }
$OutputEncoding = New-Object System.Text.UTF8Encoding $false

$REPO = 'https://github.com/bayesianstvc/FRESH'
$LATEST = "$REPO/releases/latest"
# Releases this driver was tested with. The checksum of a later release is read from its SHA256SUMS.txt.
$KNOWN = @{ '35b9a52a25d01de1202f7dd14811ce353554f57c8d4688fe139dccaef5b8fd73' = @{ name = 'FRESH-Setup-26.12.6.exe'; bytes = 830562469 } }

# ---- small helpers --------------------------------------------------------------------------------------------------
function Say($o) { $o | ConvertTo-Json -Depth 8 }
function Fail([string]$message, [int]$code = 1, $more = @{}) { $o = [ordered]@{ ok = $false; error = $message }; foreach ($k in $more.Keys) { $o[$k] = $more[$k] }; Say $o; exit $code }
# the lines of a file another process is writing (Get-Content -Tail never came back from one on a Chinese Windows 10)
function Read-Lines([string]$file, [int]$last = 0) {
  if (-not (Test-Path -LiteralPath $file)) { return }
  $f = New-Object IO.FileStream($file, [IO.FileMode]::Open, [IO.FileAccess]::Read, ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete)); try { $r = New-Object IO.StreamReader($f, [Text.Encoding]::UTF8); $l = @($r.ReadToEnd() -split "`r?`n" | Where-Object { $_ }) } finally { $f.Dispose() }
  if ($last) { $l | Select-Object -Last $last } else { $l }
}
function Read-Json([string]$file) { [IO.File]::ReadAllText($file, [Text.Encoding]::UTF8) | ConvertFrom-Json }
function Write-Json($o, [string]$file) { $t = $o | ConvertTo-Json -Depth 8; $tmp = "$file.tmp"; [IO.File]::WriteAllText($tmp, $t, (New-Object Text.UTF8Encoding $false))
  foreach ($i in 1..20) { try { Move-Item -LiteralPath $tmp -Destination $file -Force; return } catch { Start-Sleep -Milliseconds 100 } } }
function Resolve-In([string]$base, [string]$p) { if ([IO.Path]::IsPathRooted($p)) { [IO.Path]::GetFullPath($p) } else { [IO.Path]::GetFullPath((Join-Path $base $p)) } }
function Full([string]$p) { $p = $p.Trim().Trim('"'); $q = if ([IO.Path]::IsPathRooted($p)) { [IO.Path]::GetFullPath($p) } else { [IO.Path]::GetFullPath((Join-Path (Get-Location).ProviderPath $p)) }; if ($q.Length -gt 3) { $q.TrimEnd('\', '/') } else { $q } }          # a backslash at the end would swallow the quotation mark behind it

function Get-Installed {
  $r = Get-ItemProperty 'HKCU:\Software\BSTVC\FRESH' -ErrorAction SilentlyContinue
  $exe = if ($r -and $r.InstallDir) { Join-Path $r.InstallDir 'FRESH.exe' } else { '' }
  if ($exe -and (Test-Path -LiteralPath $exe)) { [pscustomobject]@{ exe = $exe; dir = $r.InstallDir.TrimEnd('\'); version = $r.Version } }
}
function Find-Installers {
  $folders = @()
  try { $folders += (New-Object -ComObject Shell.Application).NameSpace('shell:Downloads').Self.Path } catch { }
  $folders += (Join-Path $env:USERPROFILE 'Downloads'), [Environment]::GetFolderPath('Desktop'), (Get-Location).ProviderPath, (Split-Path $PSScriptRoot -Parent)
  foreach ($d in Get-PSDrive -PSProvider FileSystem -ErrorAction SilentlyContinue) { if ($d.Free) { foreach ($n in '', 'Downloads', 'Download') { $folders += (Join-Path $d.Root $n) } } }
  $seen = @{}
  foreach ($f in ($folders | Where-Object { $_ } | Select-Object -Unique)) {
    foreach ($e in Get-ChildItem -LiteralPath $f -Filter 'FRESH-Setup-*.exe' -File -ErrorAction SilentlyContinue) {
      if (-not $seen[$e.FullName]) { $seen[$e.FullName] = 1; [pscustomobject]@{ path = $e.FullName; bytes = $e.Length; complete = (@($KNOWN.Values | Where-Object { $_.bytes -eq $e.Length }).Count -gt 0 -or -not @($KNOWN.Values | Where-Object { $e.Name -like ($_.name -replace '\.exe$', '*.exe') }).Count) } } }
  }
}
# What the file is: 'published', 'damaged' (a published name, another content) or 'unknown'. The content decides, because
# browsers rename a second download ("FRESH-Setup-26.12.6 (1).exe").
function Test-Installer([string]$file, [string]$hash) {
  if ($KNOWN.ContainsKey($hash)) { return 'published' }
  $plain = (Split-Path $file -Leaf) -replace '\s*\(\d+\)(?=\.exe$)', '' -replace ' - .*(?=\.exe$)', ''; $listed = $false
  foreach ($sums in Get-ChildItem -LiteralPath (Split-Path $file -Parent) -Filter 'SHA256SUMS*.txt' -File -ErrorAction SilentlyContinue) {
    foreach ($l in Get-Content -LiteralPath $sums.FullName) { if ($l -match '^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$') { if ($Matches[1] -eq $hash -and $Matches[2] -like 'FRESH-Setup-*.exe') { return 'published' }; if ($Matches[2] -eq $plain) { $listed = $true } } } }
  if ($listed -or @($KNOWN.Values | Where-Object { $_.name -eq $plain }).Count) { 'damaged' } else { 'unknown' }
}

# ---- windows and controls -------------------------------------------------------------------------------------------
function Initialize-Ui {
  if ('FreshWin' -as [type]) { return }
  Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
  Add-Type -TypeDefinition @'
using System; using System.Text; using System.Collections.Generic; using System.Runtime.InteropServices;
public static class FreshWin {
  [DllImport("kernel32.dll")] static extern bool GetSystemTimes(out long idle, out long kernel, out long user);
  public static long[] Times() { long i, k, u; GetSystemTimes(out i, out k, out u); return new long[] { i, k + u }; }          // idle, all
  delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc p, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, EnumProc p, IntPtr l);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] static extern IntPtr GetParent(IntPtr h);
  [DllImport("user32.dll")] static extern int GetDlgCtrlID(IntPtr h);
  [DllImport("user32.dll")] static extern IntPtr GetDlgItem(IntPtr h, int id);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr SendMessageTimeout(IntPtr h, uint m, IntPtr w, string l, uint f, uint t, out IntPtr r);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr SendMessageTimeout(IntPtr h, uint m, IntPtr w, StringBuilder l, uint f, uint t, out IntPtr r);
  [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  static string Cls(IntPtr h) { var s = new StringBuilder(256); GetClassName(h, s, 256); return s.ToString(); }
  public static string Title(long h) { var s = new StringBuilder(512); GetWindowText(new IntPtr(h), s, 512); return s.ToString(); }
  public static long[] Tops(int[] pids, string cls) { var set = new HashSet<uint>(); foreach (var p in pids) set.Add((uint)p); var o = new List<long>();
    EnumWindows((h, l) => { uint pid; GetWindowThreadProcessId(h, out pid); if (set.Contains(pid) && IsWindowVisible(h) && Cls(h) == cls) o.Add(h.ToInt64()); return true; }, IntPtr.Zero); return o.ToArray(); }
  // a window put away by the user is brought back without taking the keyboard from what the user is doing
  public static bool Away(long h) { return IsIconic(new IntPtr(h)); }
  public static bool Restore(long h) { var w = new IntPtr(h); if (!IsIconic(w)) return false; ShowWindow(w, 4); return true; }
  // the box for the file name: 1148 in the dialog that opens files, 1001 inside a combo box in the one that saves them
  public static long FileBox(long dlg) { IntPtr a = IntPtr.Zero, b = IntPtr.Zero;
    EnumChildWindows(new IntPtr(dlg), (h, l) => { if (Cls(h) == "Edit" && IsWindowVisible(h)) { int id = GetDlgCtrlID(h); if (id == 1148) a = h; else if (id == 1001 && Cls(GetParent(h)) == "ComboBox") b = h; } return true; }, IntPtr.Zero);
    return (a != IntPtr.Zero ? a : b).ToInt64(); }
  public static string Text(long h) { IntPtr r; var s = new StringBuilder(4096); SendMessageTimeout(new IntPtr(h), 0x000D, new IntPtr(4096), s, 2, 5000, out r); return s.ToString(); }
  public static bool SetText(long h, string t) { IntPtr r; return SendMessageTimeout(new IntPtr(h), 0x000C, IntPtr.Zero, t, 2, 5000, out r) != IntPtr.Zero; }
  // select all and type over it, as a person does: the dialog then knows that its text has changed
  public static void TypeText(long h, string t) { IntPtr r; SendMessageTimeout(new IntPtr(h), 0x00B1, IntPtr.Zero, (string)null, 2, 5000, out r); PostMessage(new IntPtr(h), 0x00B1, IntPtr.Zero, new IntPtr(-1)); System.Threading.Thread.Sleep(60); SendMessageTimeout(new IntPtr(h), 0x00C2, new IntPtr(1), t, 2, 5000, out r); }
  public static bool Press(long dlg, int id) { var d = new IntPtr(dlg); return PostMessage(d, 0x0111, new IntPtr(id), GetDlgItem(d, id)); }
}
'@
  $script:AE = [System.Windows.Automation.AutomationElement]; $script:TS = [System.Windows.Automation.TreeScope]; $script:CT = [System.Windows.Automation.ControlType]
  $script:TRUEC = [System.Windows.Automation.Condition]::TrueCondition
}
function Get-Pids { [int[]]@(Get-Process FRESH -ErrorAction SilentlyContinue | ForEach-Object Id) }
# an open list is a window of its own, without a title: the program is the one whose title begins with its name
function Get-MainHandle { $p = Get-Pids; if ($p.Count) { @([FreshWin]::Tops($p, 'Chrome_WidgetWin_1') | Where-Object { [FreshWin]::Title($_) -like 'FRESH*' })[0] } }
function Get-Main { $h = Get-MainHandle; if ($h) { $AE::FromHandle([IntPtr][int64]$h) } }
function Get-Dialog { $p = Get-Pids; if ($p.Count) { @([FreshWin]::Tops($p, '#32770'))[0] } }
function Cond($property, $value) { New-Object System.Windows.Automation.PropertyCondition($property, $value) }
function Get-ById([string]$id, $root = $null) { if (-not $root) { $root = Get-Main }; if ($root) { $root.FindFirst($TS::Descendants, (Cond $AE::AutomationIdProperty $id)) } }
function Get-Kids($e, $type) { if ($e) { @($e.FindAll($TS::Descendants, (Cond $AE::ControlTypeProperty $CT::$type))) } }
function Get-Pattern($e, [string]$name) { $o = $null; $p = ('System.Windows.Automation.' + $name + 'Pattern' -as [type])::Pattern; if ($e -and $e.TryGetCurrentPattern($p, [ref]$o)) { $o } }
function Get-TextOf($e) { if ($e) { ((@(Get-Kids $e 'Text') | ForEach-Object { $_.Current.Name }) -join ' ') -replace '\s+', ' ' } }
# asks again until the answer is something; a page that is being drawn answers with errors for a moment
function Wait-For([scriptblock]$test, [double]$seconds = 30, [int]$every = 250) {
  $w = [Diagnostics.Stopwatch]::StartNew(); $script:lastError = $null
  do { try { $r = & $test; if ($r) { return $r } } catch { $script:lastError = $_.Exception.Message }; Start-Sleep -Milliseconds $every } while ($w.Elapsed.TotalSeconds -lt $seconds)
}
function Need([string]$what, [scriptblock]$test, [double]$seconds = 30) {
  Restore-Fresh; $r = Wait-For $test $seconds; if (-not $r) { throw "FRESH did not show $what within $seconds s$(if ($script:lastError) { ' (' + $script:lastError + ')' })." }; $r
}
function Push($e) { $p = Get-Pattern $e 'Invoke'; if (-not $p) { throw 'a control cannot be pressed' }; $p.Invoke() }
# A page that has just been drawn may not hear the first press of a button: pressed again until something has come of it
function Push-Until([string]$what, [scriptblock]$button, [scriptblock]$test, [double]$seconds = 60, [int]$times = 3) {
  foreach ($i in 1..$times) { Restore-Fresh; $e = if ($i -eq 1) { Need "the button for $what" $button } else { Note "$what`: pressed again"; Wait-For $button 5 }; if ($e) { try { Push $e } catch { if ($i -eq $times) { throw } } }; $r = Wait-For $test ($seconds / $times); if ($r) { return $r } }
  throw "FRESH did not show $what within $seconds s$(if ($script:lastError) { ' (' + $script:lastError + ')' })."
}
function Get-Nav([int]$n) { @(Get-Kids (Get-Main) 'Button') | Where-Object { $_.Current.Name -match "^$n\s" } | Select-Object -First 1 }
function Test-Shown($e) { $e -and $e.Current.BoundingRectangle.Width -gt 0 }

# ---- the program ----------------------------------------------------------------------------------------------------
function Start-Fresh {
  Initialize-Ui
  $i = Get-Installed; if (-not $i) { throw 'FRESH is not installed on this computer.' }
  if (-not (Get-Pids).Count) { Note 'starting FRESH'; Start-Process -FilePath $i.exe | Out-Null }
  $null = Need 'its window' { Get-MainHandle } 120
  $h = Get-MainHandle; if ([FreshWin]::Restore($h)) { Note 'the window of FRESH was minimized; it is open again' }
  $null = Need 'its first page' { Get-Nav 1 } 300          # the controls of a page that is not shown are not there; the steps at the top always are
  $d = Get-Dialog; if ($d) { Note "closing a dialog that was open: $([FreshWin]::Title($d))"; $null = [FreshWin]::Press($d, 2); $null = Wait-For { -not (Get-Dialog) } 5 }
  if (-not (Get-ById 'cancel') -and (Close-Question)) { Note 'a question about quitting was still open; answered with: keep it running' }
}
# Someone pressed the X during an analysis: FRESH asks "Quit and stop it / Keep it running" and waits, even after the analysis is over
function Close-Question {
  $w = @(Get-Kids (Get-Main) 'Document') | Where-Object { $v = Get-Pattern $_ 'Value'; $v -and $v.Current.Value -match 'close-choice\.html' } | Select-Object -First 1; if (-not $w) { return $false }
  $b = @(Get-Kids $w 'Button'); if ($b.Count -lt 2) { return $false }; Push $b[-1]; Start-Sleep -Milliseconds 800; $true
}
function Restore-Fresh { $h = Get-MainHandle; if ($h) { $null = [FreshWin]::Restore($h) } }

function Set-DialogFile([string]$path) {
  $d = Need 'the dialog for a file' { Get-Dialog } 20
  $box = Need 'the box for the file name' { $b = [FreshWin]::FileBox($d); if ($b -ne 0) { $b } } 15
  # a dialog that is still opening writes its own proposal into the box; the path goes in when the box has been quiet, and has to stay
  $script:boxText = $null; $null = Wait-For { $t = [FreshWin]::Text($box); $same = $t -eq $script:boxText; $script:boxText = $t; $same } 6 500
  $ok = $false
  foreach ($i in 1..10) { [FreshWin]::TypeText($box, $path); Start-Sleep -Milliseconds 150; if ([FreshWin]::Text($box) -ne $path) { $null = [FreshWin]::SetText($box, $path) }; Start-Sleep -Milliseconds 450; if ([FreshWin]::Text($box) -eq $path) { $ok = $true; break } }
  if (-not $ok) { throw "the dialog for a file kept its own text: $([FreshWin]::Text($box))" }
  $null = [FreshWin]::Press($d, 1)
  if (-not (Wait-For { -not (Get-Dialog) } 15)) { throw "the dialog for a file did not accept: $path" }
}
function Set-File([string]$id, [string]$path) {
  $leaf = Split-Path $path -Leaf
  foreach ($try in 1..3) {
    Restore-Fresh
    Push (Need "the button for $id" { Get-ById $id })
    try { Set-DialogFile $path } catch { if ($try -eq 3) { throw }; Note "once more: $($_.Exception.Message)"; $d = Get-Dialog; if ($d) { $null = [FreshWin]::Press($d, 2) }; Start-Sleep 1; continue }
    return
  }
}
function Get-SelectValue($e) { $v = Get-Pattern $e 'Value'; if ($v) { $v.Current.Value } }
function Set-Choice([string]$id, [string]$value) {
  # an empty value takes the first entry (a dash: nothing chosen)
  foreach ($try in 1..5) {          # a list of a window that was put away does not open; Need brings the window back
    $e = Need "the list $id" { Get-ById $id }
    $now = Get-SelectValue $e
    if ($value -and $now -eq $value) { return }
    if (-not $value -and ($now -eq '' -or $now -eq [string][char]0x2014)) { return }
    $x = Get-Pattern $e 'ExpandCollapse'; if ($x -and $x.Current.ExpandCollapseState -eq 'Collapsed') { $x.Expand() }
    $null = Wait-For { @(Get-Kids (Get-ById $id) 'ListItem').Count } 3 100
    $items = @(Get-Kids (Get-ById $id) 'ListItem')
    if (-not $items.Count) { $items = @(Get-Kids (Get-Main) 'ListItem' | Where-Object { $_.Current.Name -eq $value }) }
    if (-not $items.Count) { if ($try -eq 5) { throw "the list $id stayed empty: the page was not ready. Start the same job again" }; Note "the list $id is not filled yet, once more"; Start-Sleep -Milliseconds (700 * $try); continue }          # the page is still being drawn
    $hit = if ($value) { $items | Where-Object { $_.Current.Name -eq $value } | Select-Object -First 1 } else { $items | Select-Object -First 1 }
    if (-not $hit) { throw "the list $id does not offer '$value' (it offers: $(($items | ForEach-Object { $_.Current.Name }) -join ', '))" }
    $s = Get-Pattern $hit 'SelectionItem'; if ($s) { $s.Select() } else { Push $hit }
    $x = Get-Pattern (Get-ById $id) 'ExpandCollapse'; if ($x -and $x.Current.ExpandCollapseState -eq 'Expanded') { $x.Collapse() }
    if (Wait-For { $n = Get-SelectValue (Get-ById $id); if ($value) { $n -eq $value } else { $n -eq '' -or $n -eq [string][char]0x2014 } } 4 150) { return }
  }
  throw "the list $id did not take '$value'"
}
function Set-Radio([string]$id, [int]$index) {
  foreach ($try in 1..4) {
    $r = @(Get-Kids (Need "the choice $id" { Get-ById $id }) 'RadioButton'); if ($r.Count -le $index) { Start-Sleep -Milliseconds 300; continue }
    $p = Get-Pattern $r[$index] 'SelectionItem'; if ($p.Current.IsSelected) { return }; $p.Select()
    if (Wait-For { (Get-Pattern (@(Get-Kids (Get-ById $id) 'RadioButton')[$index]) 'SelectionItem').Current.IsSelected } 4 150) { return }
  }
  throw "the choice $id was not taken"
}
function Set-Checks([string]$id, [string[]]$wanted) {
  foreach ($try in 1..4) {
    $boxes = @(Get-Kids (Need "the list of $id" { Get-ById $id }) 'CheckBox'); $names = @($boxes | ForEach-Object { $_.Current.Name })
    $miss = @($wanted | Where-Object { $names -cnotcontains $_ }); if ($miss.Count) { if ($try -eq 4) { throw "$id does not offer: $($miss -join ', ') (it offers: $($names -join ', '))" }; Start-Sleep -Milliseconds 500; continue }
    foreach ($b in $boxes) { $t = Get-Pattern $b 'Toggle'; if (($t.Current.ToggleState -eq 'On') -ne ($wanted -ccontains $b.Current.Name)) { $t.Toggle(); Start-Sleep -Milliseconds 120 } }
    Start-Sleep -Milliseconds 300
    $on = @(@(Get-Kids (Get-ById $id) 'CheckBox') | Where-Object { (Get-Pattern $_ 'Toggle').Current.ToggleState -eq 'On' } | ForEach-Object { $_.Current.Name })
    if (-not (Compare-Object @($on | Sort-Object) @($wanted | Sort-Object) -SyncWindow 0)) { return }
  }
  throw "the choices of $id were not taken"
}
function Set-Number([string]$id, [double]$value) {
  $text = $value.ToString('R', [Globalization.CultureInfo]::InvariantCulture)
  foreach ($try in 1..4) {
    $v = Get-Pattern (Need "the box $id" { Get-ById $id }) 'Value'; $v.SetValue($text); Start-Sleep -Milliseconds 400
    $n = 0.0; if ([double]::TryParse((Get-Pattern (Get-ById $id) 'Value').Current.Value, [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$n) -and [Math]::Abs($n - $value) -le 1e-9 * [Math]::Abs($value)) { return }
  }
  throw "the box $id did not take $text"
}

# ---- a job ----------------------------------------------------------------------------------------------------------
$script:progress = $null
function Note([string]$text) {
  if ($script:progress) { $line = '{0:HH:mm:ss} {1}' -f (Get-Date), $text; [IO.File]::AppendAllText((Join-Path $script:progress.out 'log.txt'), $line + "`r`n", (New-Object Text.UTF8Encoding $false)) }
}
function Set-State([string]$state, [string]$stage, $more = @{}) {
  $o = [ordered]@{ state = $state; stage = $stage; job = $script:progress.job; out = $script:progress.out; process = $PID; started = $script:progress.started; updated = (Get-Date -Format s); seconds = [int]((Get-Date) - $script:progress.t0).TotalSeconds }
  if ($stage) { $script:progress.stage = $stage } else { $o.stage = $script:progress.stage }          # no stage: a sign of life only
  foreach ($k in $more.Keys) { $o[$k] = $more[$k] }
  Write-Json $o (Join-Path $script:progress.out 'progress.json'); if ($stage) { Note $stage }
}
# How busy the analysis and the computer are, over two seconds: so that nobody takes a slow run for a dead one.
function Get-Work {
  Initialize-Ui
  $sum = { $s = 0.0; foreach ($p in @(Get-Process -Name 'fresh-engine', 'fresh-compute' -ErrorAction SilentlyContinue)) { try { $s += $p.TotalProcessorTime.TotalSeconds } catch { } }; $s }
  $w = [Diagnostics.Stopwatch]::StartNew(); $a = & $sum; $m = [FreshWin]::Times(); Start-Sleep 2; $b = & $sum; $n = [FreshWin]::Times(); $busy = [Math]::Max(0.0, [Math]::Round(($b - $a) / $w.Elapsed.TotalSeconds, 2)); $load = if ($n[1] -gt $m[1]) { [int](100 * (1 - ($n[0] - $m[0]) / ($n[1] - $m[1]))) }
  [ordered]@{ processors_busy_for_fresh = $busy; processors_of_the_computer = [Environment]::ProcessorCount; load_of_the_computer_pct = $load }
}
function Test-Driver($id) { $q = Get-Process -Id ([int]$id) -ErrorAction SilentlyContinue; [bool]($q -and $q.ProcessName -match 'powershell|pwsh') }
function Has($o, [string]$n) { $o -and ($o.PSObject.Properties.Name -contains $n) -and $null -ne $o.$n -and "$($o.$n)" -ne '' }

function Get-RunFolders { $i = Get-Installed; if ($i) { $d = Join-Path $i.dir 'resources\payload\runs\fresh'; if (Test-Path -LiteralPath $d) { @(Get-ChildItem -LiteralPath $d -Directory | ForEach-Object Name) } else { @() } } }

# The page is drawn anew after some of the choices, and on a busy computer that can undo a choice made meanwhile. So everything
# is read back when the page has come to rest, and set again until it is what the job says.
function Set-Model($j) {
  foreach ($round in 1..5) {
    Set-ModelOnce $j; Start-Sleep -Milliseconds (900 + 600 * $round); $d = @(Test-Model $j); if (-not $d.Count) { Start-Sleep -Milliseconds 900; $d = @(Test-Model $j) }
    if (-not $d.Count) { return }; Note "the page changed a choice, once more: $($d -join '; ')"
  }
  throw "FRESH did not keep the choices of the job: $($d -join '; ')"
}
function Test-Model($j) {
  $dash = [string][char]0x2014; $is = { param($id, $want) $v = "$(Get-SelectValue (Get-ById $id))"; if ($v -eq $dash) { $v = '' }; if ($v -cne "$want") { "$id is '$v', not '$want'" } }
  $on = { param($id) @(@(Get-Kids (Get-ById $id) 'CheckBox') | Where-Object { (Get-Pattern $_ 'Toggle').Current.ToggleState -eq 'On' } | ForEach-Object { $_.Current.Name }) }
  $same = { param($id, $want) $o = @(& $on $id); if (Compare-Object @($o | Sort-Object) @($want | Sort-Object) -SyncWindow 0 -CaseSensitive) { "$id has '$($o -join ', ')', not '$($want -join ', ')'" } }
  $radio = { param($id, $index) $r = @(Get-Kids (Get-ById $id) 'RadioButton'); if ($r.Count -le $index -or -not (Get-Pattern $r[$index] 'SelectionItem').Current.IsSelected) { "$id is another one" } }
  & $is 'own_x' $j.x; & $is 'own_y' $j.y; & $radio 'own_coord' (@('lonlat', 'm', 'km').IndexOf([string]$j.coordinates)); & $is 'own_time' $(if (Has $j 'time') { $j.time }); & $is 'own_area' $(if (Has $j 'area') { $j.area })
  $resp = @($j.responses); foreach ($n in 1..3) { if ($n -le $resp.Count) { & $is "own_resp$n" $resp[$n - 1].column; & $radio "own_type$n" (@('occurrence', 'count', 'proportion', 'positive').IndexOf([string]$resp[$n - 1].type)) } else { & $is "own_resp$n" '' } }
  if ((Has $j 'area') -and @($resp | Where-Object { $_.type -eq 'occurrence' }).Count) { $a = if (Has $j 'occurrence_area') { [double]$j.occurrence_area } else { 1.0 }; $t = "$((Get-Pattern (Get-ById 'own_occ_area') 'Value').Current.Value)"; $n = 0.0; if (-not [double]::TryParse($t, [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$n) -or [Math]::Abs($n - $a) -gt 1e-9 * $a) { "own_occ_area is '$t', not '$a'" } }
  & $same 'own_factors' @($j.factors); if (Has $j 'time') { & $same 'own_dev' $(if (Has $j 'deviation') { @($j.deviation) } else { @() }) }
}
function Set-ModelOnce($j) {
  Set-Choice 'own_x' $j.x; Set-Choice 'own_y' $j.y
  $unit = @('lonlat', 'm', 'km').IndexOf([string]$j.coordinates); if ($unit -lt 0) { throw "coordinates must be lonlat, m or km, not '$($j.coordinates)'" }
  Set-Radio 'own_coord' $unit
  Set-Choice 'own_time' $(if (Has $j 'time') { [string]$j.time } else { '' })
  $resp = @($j.responses); if ($resp.Count -lt 1 -or $resp.Count -gt 3) { throw 'a job has one, two or three responses' }
  foreach ($n in 1..3) {
    if ($n -le $resp.Count) { $k = @('occurrence', 'count', 'proportion', 'positive').IndexOf([string]$resp[$n - 1].type); if ($k -lt 0) { throw "the type of a response is occurrence, count, proportion or positive, not '$($resp[$n - 1].type)'" }
      Set-Choice "own_resp$n" $resp[$n - 1].column; Set-Radio "own_type$n" $k }
    else { Set-Choice "own_resp$n" '' }
  }
  Set-Choice 'own_area' $(if (Has $j 'area') { [string]$j.area } else { '' })
  Set-Checks 'own_factors' @($j.factors)
  if ((Has $j 'area') -and @($resp | Where-Object { $_.type -eq 'occurrence' }).Count) { $a = if (Has $j 'occurrence_area') { [double]$j.occurrence_area } else { 1 }; $null = Need 'the box for the area of the probability' { Get-ById 'own_occ_area' } 20; Set-Number 'own_occ_area' $a }
  if (Has $j 'time') { $dev = @(); if (Has $j 'deviation') { $dev = @($j.deviation) }; $null = Need 'the list of year deviations' { Get-ById 'own_dev' } 20; Set-Checks 'own_dev' $dev }
}
function Invoke-OwnModel($j, [string]$base) {
  $table = Resolve-In $base $j.table; if (-not (Test-Path -LiteralPath $table)) { throw "the table is not there: $table" }
  $grid = if (Has $j 'grid') { Resolve-In $base $j.grid } else { '' }; if ($grid -and -not (Test-Path -LiteralPath $grid)) { throw "the grid table is not there: $grid" }
  $script:inputs = [ordered]@{ table = (Get-FileHash -LiteralPath $table -Algorithm SHA256).Hash.ToLower() }; if ($grid) { $script:inputs.grid = (Get-FileHash -LiteralPath $grid -Algorithm SHA256).Hash.ToLower() }
  Set-State 'running' 'reading the tables into FRESH'
  Push (Need 'the Data page' { Get-Nav 1 })
  $drop = Get-ById 'own_grid_drop'; if ($drop) { Push $drop; $null = Wait-For { -not (Get-ById 'own_grid_drop') } 10 }
  $before = Get-TextOf (Get-ById 'own_state'); $other = [bool](Get-ById 'own_use')          # an earlier table is still there: the new one must be waited for
  Set-File 'own_table' $table
  # the page has taken the table when the button appears, or says why it did not
  $null = Need 'the table' { (Get-ById 'own_use') -or ((Get-TextOf (Get-ById 'own_state')) -ne $before) } 120
  Start-Sleep -Milliseconds 700
  $null = Wait-For { Get-ById 'own_use' } 15
  $lines = 0; $read = New-Object IO.StreamReader($table); while ($null -ne ($l = $read.ReadLine())) { if ($l.Trim()) { $lines++ } }; $read.Close(); $lines--
  $rows = { $m = [regex]::Match((Get-TextOf (Get-ById 'own_state')), '\d[\d,]*'); if ($m.Success) { [long]($m.Value -replace ',', '') } }
  if (Get-ById 'own_use') {
    if ($other) { Start-Sleep 3; $null = Wait-For { ((Get-TextOf (Get-ById 'own_state')) -ne $before) -or ((& $rows) -eq $lines) } 120 }          # a large table takes its time
    if (-not (Wait-For { (& $rows) -eq $lines } 20)) { $lines = @(Import-Csv -LiteralPath $table -Header (1..2000 | ForEach-Object { "c$_" })).Count - 1          # a cell may hold a line break
      if ((& $rows) -ne $lines) { if ($other) { throw "FRESH did not take the table; it still has the one before. It says: $(Get-TextOf (Get-ById 'own_state'))" }; Note "the table has $lines rows, FRESH names $(& $rows)" } }
  }
  $s = Get-TextOf (Get-ById 'own_state'); if (-not (Get-ById 'own_use')) { throw "FRESH refused the table: $s" }
  if ($grid) { Set-File 'own_grid' $grid; $null = Need 'the grid table' { (Get-ById 'own_grid_drop') -or ((Get-TextOf (Get-ById 'own_state')) -ne $s) } 300; $null = Wait-For { Get-ById 'own_grid_drop' } 60
    if (-not (Get-ById 'own_grid_drop')) { throw "FRESH refused the grid table: $(Get-TextOf (Get-ById 'own_state'))" } }
  Note ('FRESH says: ' + (Get-TextOf (Get-ById 'own_state')))
  Set-State 'running' 'setting up the model'
  $null = Push-Until 'the Model page' { Get-ById 'own_use' } { $e = Get-ById 'own_x'; Test-Shown $e } 90
  Set-Model $j
}
function Invoke-BuiltIn($j) {
  # the two cases of the paper: 'saved' opens the results of the paper, 'quick' refits with the leading factors, 'paper' with all of them
  $mark = switch -Regex ([string]$j.builtin) { 'wenchuan' { 'GeoSVC'; break } 'yangtze' { 'GeoSTVC'; break } default { throw "builtin is wenchuan or yangtze, not '$($j.builtin)'" } }
  Set-State 'running' "opening the built-in case $($j.builtin)"
  Push (Need 'the Data page' { Get-Nav 1 })
  Push (Need 'the card of the case' { @(Get-Kids (Get-Main) 'Button') | Where-Object { $_.Current.Name -match "^$mark\s" } | Select-Object -First 1 })
  # the page may still show the case chosen before: the new one is there when its model is named
  $null = Need 'the case' { (Get-ById 'open_saved') -and ((Get-TextOf (Get-ById 'preview')) -match "\b$mark\b") } 60; Start-Sleep 1
  if ($j.mode -eq 'saved') { Push (Get-ById 'open_saved'); return $true }
  Push (Need 'the Model page' { Get-Nav 2 }); $null = Need 'the model of the case' { Get-ById 'model_terms' } 60
  Start-Sleep 1
  $p = @(Get-Kids (Get-ById 'model_panel') 'Button'); $i = if ($j.mode -eq 'paper') { 1 } else { 0 }; if ($p.Count -gt 1) { Push $p[$i]; Start-Sleep 2 }
  $false
}
function Wait-Results {
  # the results page shows its button for saving; the page changes by itself when the run it started has completed
  $null = Need 'the results' { Test-Shown (Get-ById 'save_all') } 180
}
function Wait-Saved([string]$file, [int]$seconds) {
  # there and complete: its size stands still (a large file may still be growing when the time is over, so growth extends it)
  $size = -1; $w = [Diagnostics.Stopwatch]::StartNew()
  while ($w.Elapsed.TotalSeconds -lt $seconds) { $f = Get-Item -LiteralPath $file -ErrorAction SilentlyContinue; $n = if ($f) { $f.Length } else { -1 }; if ($n -gt 0 -and $n -eq $size) { try { $q = [IO.File]::Open($file, 'Open', 'Read', 'None'); $q.Close(); return $true } catch { } }; if ($n -gt $size) { $w.Restart() }; $size = $n; Start-Sleep -Milliseconds 800 }
  $false
}
function Test-Zip([string]$file, [string]$data) {          # a results file of FRESH, of these data
  try { Add-Type -AssemblyName System.IO.Compression.FileSystem; $z = [IO.Compression.ZipFile]::OpenRead($file); try { $e = $z.Entries | Where-Object { $_.Name -eq 'README.txt' } | Select-Object -First 1; if (-not $e) { return $false }; $q = New-Object IO.StreamReader($e.Open(), [Text.Encoding]::UTF8); $t = $q.ReadToEnd(); $q.Close(); $t -match '^\W*FRESH' -and (-not $data -or $t -match ('(?m)^Data: ' + [regex]::Escape($data) + '\s*$')) } finally { $z.Dispose() } } catch { $false }
}
function Save-Results($j, [string]$out) {
  $years = @(); if (Has $j 'years') { $years = @($j.years) }; if (-not $years.Count) { $years = @('') }
  $files = @()
  foreach ($y in $years) {
    $name = if ("$y") { "FRESH-results-$y.zip" } else { 'FRESH-results.zip' }; $zip = Join-Path $out $name
    $taken = { param($f) (Test-Path -LiteralPath $f) -or (Test-Path -LiteralPath ($f -replace '\.zip$', '')) }          # an old folder of results is never taken for the new one
    if (& $taken $zip) { $zip = Join-Path $out ($name -replace '\.zip$', ('-{0:HHmmss}.zip' -f (Get-Date))) }
    Set-State 'running' ('saving the results' + $(if ("$y") { " of the year $y" }))
    if ("$y") { if (Wait-For { Get-ById 'rs_year' } 20) { Set-Choice 'rs_year' "$y"; Start-Sleep 2 } else { Note 'this result has no years to choose from'; $name = 'FRESH-results.zip'; $zip = Join-Path $out $name; if (& $taken $zip) { $zip = Join-Path $out ('FRESH-results-{0:HHmmss}.zip' -f (Get-Date)) } } }
    $saved = $false
    foreach ($try in 1..3) {
      Restore-Fresh; Push (Need 'the button for saving' { Get-ById 'save_all' })
      $d = $null; $last = ''; $again = 0; $quiet = [Diagnostics.Stopwatch]::StartNew()          # the file is prepared first: every figure is drawn and every table is written
      while (-not $d) { $d = Wait-For { Get-Dialog } 5 400; if (-not $d) { $t = ''; try { $t = Get-TextOf (Get-ById 'save_state') } catch { }; Set-State 'running' '' @{ page = $t }; if ($t -ne $last) { $last = $t; $quiet.Restart() }; if (-not (Get-Pids).Count) { throw 'FRESH was closed while it prepared the results file' }; if (-not "$t".Trim() -and $quiet.Elapsed.TotalSeconds -gt 12) { Note 'the button for saving: pressed again'; $quiet.Restart(); if ((++$again) -gt 20) { break }; try { Restore-Fresh; Push (Get-ById 'save_all') } catch { } }; if ($quiet.Elapsed.TotalSeconds -gt 600) { break } } }
      if (-not $d) { Note "no dialog for saving came: $last"; continue }
      $asked = Get-Date; try { Set-DialogFile $zip } catch { Note "once more: $($_.Exception.Message)"; $d = Get-Dialog; if ($d) { $null = [FreshWin]::Press($d, 2) }; Start-Sleep 1; continue }
      if (Wait-Saved $zip 25) { $saved = $true; break }
      # not where it was asked for: the program may have kept its own folder or name
      $places = @((Join-Path $env:USERPROFILE 'Downloads'), [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('MyDocuments'), (Get-Location).ProviderPath) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
      $strays = @(Get-ChildItem -Path $places -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^FRESH-.*\.zip$' -and $_.LastWriteTime -ge $asked.AddSeconds(-5) } | Sort-Object LastWriteTime -Descending)
      $data = if (Has $j 'table') { [IO.Path]::GetFileNameWithoutExtension([string]$j.table) } else { '' }
      foreach ($q in $strays) { if ((Wait-Saved $q.FullName 600) -and (Test-Zip $q.FullName $data)) { Note "the program saved $($q.FullName); copied to the folder of the run"; Copy-Item -LiteralPath $q.FullName -Destination $zip -Force; $saved = $true; break } }
      if ($saved) { break }
      Note 'the results file did not appear, once more'
    }
    if ($again -and ($d = Wait-For { Get-Dialog } 3)) { $null = [FreshWin]::Press($d, 2) }          # the second press was heard as well
    if (-not $saved) { throw "FRESH did not save the results file. It says: $(Get-TextOf (Get-ById 'save_state'))" }
    $folder = Join-Path $out ([IO.Path]::GetFileNameWithoutExtension($zip)); Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($zip, $folder)
    $files += [ordered]@{ year = "$y"; zip = $zip; folder = $folder; bytes = (Get-Item -LiteralPath $zip).Length }
  }
  , $files
}
function Test-Saved($j, $files) {          # the saved tables name the model that was computed: it has to be the one of the job
  if (Has $j 'builtin') { return }
  foreach ($f in $files) {
    $data = [IO.Path]::GetFileNameWithoutExtension([string]$j.table); if (-not (Test-Zip $f.zip $data)) { throw "the saved results are not those of the table '$data'. Start the job again" }
    $fac = @(Import-Csv -LiteralPath (Join-Path $f.folder 'factors.csv') -Encoding UTF8 | Where-Object kind -eq 'coefficient surface'); $r = @(Import-Csv -LiteralPath (Join-Path $f.folder 'responses.csv') -Encoding UTF8); $bad = @()
    if (Compare-Object @($fac.name | Sort-Object) @(@($j.factors) | Sort-Object) -SyncWindow 0 -CaseSensitive) { $bad += "factors: $($fac.name -join ', ')" }
    $dev = @($fac | Where-Object changes_by_year -eq 'yes' | ForEach-Object name); $want = if ((Has $j 'time') -and (Has $j 'deviation')) { @($j.deviation) } else { @() }
    if (Compare-Object @($dev | Sort-Object) @($want | Sort-Object) -SyncWindow 0 -CaseSensitive) { $bad += "factors that change by year: '$($dev -join ', ')'" }
    if ((@($r | ForEach-Object { "$($_.name)|$($_.type)" }) -join "`n") -cne (@($j.responses | ForEach-Object { "$($_.column)|$($_.type)" }) -join "`n")) { $bad += "responses: $(($r | ForEach-Object { $_.name + ' ' + $_.type }) -join ', ')" }
    $area = if (Has $j 'area') { [string]$j.area } else { '' }; foreach ($q in $r | Where-Object { @('occurrence', 'count') -contains $_.type }) { if ([string]$q.area_column -cne $area) { $bad += "area of the units: '$($q.area_column)'" } }
    if (Has $j 'area') { foreach ($q in $r | Where-Object type -eq 'occurrence') { $t = Join-Path $f.folder "tables\$($q.id)\prediction.csv"; if (Test-Path -LiteralPath $t) { $v = @(Import-Csv -LiteralPath $t -Encoding UTF8 | Where-Object quantity -eq 'area_km2'); $a = if (Has $j 'occurrence_area') { [double]$j.occurrence_area } else { 1.0 }; if ($v.Count -and [Math]::Abs([double]::Parse($v[0].value, [Globalization.CultureInfo]::InvariantCulture) - $a) -gt 1e-6 * $a) { $bad += "the probability on $($v[0].value) km2" } } } }
    if ($bad.Count) { throw "the saved results are not those of the job ($($bad -join '; ')). Start the job again" }
  }
}
function Invoke-Job([string]$jobFile, [string]$out) {
  $j = Read-Json $jobFile; $base = Split-Path $jobFile -Parent
  Set-State 'running' 'opening FRESH'; Start-Fresh
  if (Get-ById 'cancel') { throw 'FRESH is running another analysis. Wait for it, or cancel it in the program, and start the job again.' }
  $old = @(Get-RunFolders); $opened = $false; $fit = $null
  if (Has $j 'builtin') { $opened = Invoke-BuiltIn $j } else { Invoke-OwnModel $j $base }
  if (-not $opened) {
    if (Has $j 'threads') { Set-Choice 'run_threads' "$($j.threads)" }
    Start-Sleep -Milliseconds 800
    $hint = Get-TextOf (Get-ById 'run_hint'); $threads = Get-SelectValue (Get-ById 'run_threads')
    if (-not (Has $j 'builtin')) { Note ('model: ' + (Get-TextOf (Get-ById 'own_summary'))) }
    if (-not (Has $j 'builtin')) { $d = @(Test-Model $j); if ($d.Count) { Note "once more: $($d -join '; ')"; Set-Model $j } }
    $begun = { (Get-ById 'cancel') -or @(Get-RunFolders | Where-Object { $old -notcontains $_ }).Count }; Push (Need 'the button Run' { Get-ById 'run' })
    if (-not (Wait-For $begun 30)) { $e = Get-ById 'run'; if ($e -and -not (& $begun)) { Note 'the button Run: pressed again'; Push $e } }
    if (-not (Wait-For $begun 45)) { throw "FRESH did not start the analysis. It says: $(Get-TextOf (Get-ById 'run_hint'))" }
    $id = Wait-For { Get-RunFolders | Where-Object { $old -notcontains $_ } | Select-Object -Last 1 } 20
    $clock = [Diagnostics.Stopwatch]::StartNew(); $said = ''; $looked = Get-Date; $summary = Join-Path (Get-Installed).dir "resources\payload\runs\fresh\$id\result\summary.json"
    Set-State 'running' 'the analysis runs' @{ run = $id; threads = $threads }
    while ($true) {
      if (Test-Path -LiteralPath (Join-Path $out 'stop')) {          # the page is drawn anew every second: a click can meet a button that is gone already
        Set-State 'running' 'cancelling on request'; $gone = $false
        foreach ($i in 1..12) { try { $c = Get-ById 'cancel'; if (-not $c) { $gone = $true; break }; Push $c } catch { }; if (Wait-For { -not (Get-ById 'cancel') } 5) { $gone = $true; break } }
        throw $(if ($gone) { 'the analysis was cancelled on request' } else { 'the analysis could not be cancelled; the button Cancel is on the page Run of FRESH' }) }
      if (-not (Get-Pids).Count) { throw 'FRESH was closed while the analysis ran; the run was stopped with it' }
      if ($id -and (Test-Path -LiteralPath $summary)) { break }
      $away = [FreshWin]::Away([long](Get-MainHandle)); $active = $true; if (-not $away) { try { $active = [bool](Get-ById 'cancel') } catch { } }          # a window that was put away shows nothing: then only the files of the run count
      $diary = if ($id) { Join-Path (Get-Installed).dir "resources\payload\runs\fresh\$id" }; $beat = if ($diary) { @(Get-ChildItem -LiteralPath $diary -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime)[-1] }
      if ($away -and $beat -and ((Get-Date) - $beat.LastWriteTime).TotalMinutes -gt 20 -and ((Get-Date) - $looked).TotalMinutes -gt 20) { $looked = Get-Date; Restore-Fresh }
      $t = ''; if ($active) { try { $t = Get-TextOf (Get-ById 'run_panel') } catch { } }
      if ($t.Trim()) { $bare = $t -replace '\d+ (min \d+ s|s)\b', ''          # the times move every second; a line is written when a stage has changed
        if ($bare -ne $said) { $said = $bare; Note ('  ' + $t) }; Set-State 'running' '' @{ run = $id; threads = $threads; page = $t } }
      if (-not $active -and $clock.Elapsed.TotalSeconds -gt 10) { Start-Sleep 3; if (-not (Test-Path -LiteralPath $summary) -and -not [FreshWin]::Away([long](Get-MainHandle)) -and -not (Get-ById 'cancel')) { throw "the analysis ended without results. FRESH says: $(Get-TextOf (Get-ById 'run_panel'))" } }
      Start-Sleep 2
    }
    $fit = [int]$clock.Elapsed.TotalSeconds; Note "the analysis is complete after $fit s"
    if (-not (Wait-For { Restore-Fresh; Test-Shown (Get-ById 'save_all') } 30)) { Push (Get-Nav 4) }
  }
  Wait-Results
  $files = Save-Results $j $out; Test-Saved $j $files
  $result = [ordered]@{ ok = $true; job = $jobFile; run = $id; analysis_seconds = $fit; threads = $threads; version = (Get-Installed).version; results = $files }
  if (-not (Has $j 'builtin')) { $result.inputs = $script:inputs; $k = [ordered]@{}; foreach ($q in $j.PSObject.Properties) { if ($q.Name -ne 'about') { $k[$q.Name] = $q.Value } }; $result.job_as_run = $k }
  Write-Json $result (Join-Path $out 'result.json'); Set-State 'done' 'done' @{ result = (Join-Path $out 'result.json') }
}

# ---- Python ---------------------------------------------------------------------------------------------------------
# The first Python on this computer that has what is needed is used as it is; otherwise one is set up in a folder of its
# own (nothing else on the computer is changed), from the files listed in wheels.txt.
function Test-Python([string]$exe, [string[]]$modules) {
  if (-not $exe) { return $false }
  $code = 'import sys, importlib.util as u; sys.exit(0 if sys.version_info[:2] >= (3, 10) and all(u.find_spec(m) for m in sys.argv[1:]) else 1)'
  $old = $ErrorActionPreference; $ErrorActionPreference = 'SilentlyContinue'; try { & $exe -I -c $code @modules 2>$null | Out-Null; $LASTEXITCODE -eq 0 } catch { $false } finally { $ErrorActionPreference = $old }
}
function Find-Pythons {
  $o = @(); $old = $ErrorActionPreference; $ErrorActionPreference = 'SilentlyContinue'
  try {
    foreach ($c in @(Get-Command python.exe, python3.exe -All)) { if ($c.Source -notmatch 'WindowsApps') { $o += $c.Source } }
    if (Get-Command py.exe) { foreach ($l in @(py.exe -0p 2>$null)) { if ($l -match '([A-Za-z]:\\.+python\.exe)\s*$') { $o += $Matches[1] } } }
    $o += @(Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe", "$env:ProgramFiles\Python3*\python.exe", "$env:USERPROFILE\anaconda3\python.exe", "$env:USERPROFILE\miniconda3\python.exe", "$env:ProgramData\anaconda3\python.exe", "$env:ProgramData\miniconda3\python.exe" | ForEach-Object FullName)
  } finally { $ErrorActionPreference = $old }
  $o | Select-Object -Unique
}
function Invoke-Quiet([string]$exe, [string[]]$arguments, [string]$log) {
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'; try { & $exe @arguments 2>&1 | ForEach-Object { [IO.File]::AppendAllText($log, "$_`r`n") }; $LASTEXITCODE } finally { $ErrorActionPreference = $old }
}
function Get-PyNeeds([switch]$Maps) { @{ modules = @('numpy', 'pandas', 'openpyxl', 'matplotlib', 'docx', 'python_calamine') + $(if ($Maps) { 'geopandas', 'rasterio', 'requests', 'netCDF4' }); names = @('numpy', 'pandas', 'openpyxl', 'matplotlib', 'python-docx', 'python-calamine') + $(if ($Maps) { 'geopandas', 'rasterio', 'requests', 'netCDF4' }) } }
function Get-PyHome { Join-Path $env:LOCALAPPDATA 'FRESH-assistant' }
function Find-Ready([switch]$Maps) {
  $h = Get-PyHome; $own = @((Join-Path $h 'python\Scripts\python.exe'), (Join-Path $h 'python\tools\python.exe')); $need = (Get-PyNeeds -Maps:$Maps).modules
  @($own + @(Find-Pythons)) | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Where-Object { Test-Python $_ $need } | Select-Object -First 1
}
# Many pieces of many files at once, from PyPI and two mirrors, the faster ones more often: slow lines are often slow per
# connection, not as a whole. Every file is checked against its SHA-256 in wheels.txt afterwards.
function Get-Files($files, [string]$folder, [scriptblock]$say) {
  if (-not ('FreshGet' -as [type])) { Add-Type -TypeDefinition @'
using System; using System.IO; using System.Linq; using System.Net; using System.Threading; using System.Threading.Tasks; using System.Collections.Generic;
public static class FreshGet {
  static readonly string[] Hosts = { "https://files.pythonhosted.org/packages/", "https://pypi.tuna.tsinghua.edu.cn/packages/", "https://mirrors.aliyun.com/pypi/packages/" };
  static readonly double[] Cost = { 0, 0, 0 }; static readonly object G = new object();
  public static long Got, All; public static string Error = ""; public static volatile bool Done;
  static int Pick(int n) { lock (G) { if (n < 9 || n % 10 == 0) return n % 3; int b = 0; for (int i = 1; i < 3; i++) if (Cost[i] < Cost[b]) b = i; return b; } }
  static byte[] Part(string path, long a, long b, int n) { Exception last = null; bool whole = path.StartsWith("https://");
    for (int k = 0; k < 9; k++) { int h = Pick(n + k); var t = DateTime.UtcNow; try { var r = (HttpWebRequest)WebRequest.Create(whole ? path : Hosts[h] + path); r.AddRange(a, b); r.Timeout = 30000; r.ReadWriteTimeout = 30000; r.UserAgent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)";
      using (var s = r.GetResponse()) using (var i = s.GetResponseStream()) using (var m = new MemoryStream()) { var q = new byte[16384]; int c; while ((c = i.Read(q, 0, q.Length)) > 0) { m.Write(q, 0, c); if (m.Length > b - a + 1 || (DateTime.UtcNow - t).TotalSeconds > 90) throw new IOException("too slow or not a piece"); }
        if (m.Length != b - a + 1) throw new IOException("a piece is short"); if (!whole) lock (G) Cost[h] = Cost[h] * 0.7 + 0.3 * (DateTime.UtcNow - t).TotalSeconds; Interlocked.Add(ref Got, m.Length); return m.ToArray(); } }
      catch (Exception e) { last = e; if (!whole) lock (G) Cost[h] += 30; Thread.Sleep(300 * (k + 1)); } } throw last; }
  public static void Start(string[] paths, long[] sizes, string[] files, int n) { ServicePointManager.DefaultConnectionLimit = 128; ServicePointManager.Expect100Continue = false; ServicePointManager.SecurityProtocol |= (SecurityProtocolType)3072; Got = 0; All = sizes.Sum(); Error = ""; Done = false; ThreadPool.SetMinThreads(n + 8, n + 8);
    const int S = 131072; var todo = new List<Tuple<int, long>>(); for (int f = 0; f < files.Length; f++) { using (var o = new FileStream(files[f], FileMode.Create)) o.SetLength(sizes[f]); for (long a = 0; a < sizes[f]; a += S) todo.Add(Tuple.Create(f, a)); }
    Task.Factory.StartNew(() => { try { Parallel.For(0, todo.Count, new ParallelOptions { MaxDegreeOfParallelism = n }, k => { int f = todo[k].Item1; long a = todo[k].Item2; var d = Part(paths[f], a, Math.Min(sizes[f], a + S) - 1, k); lock (files[f]) using (var o = new FileStream(files[f], FileMode.Open, FileAccess.Write, FileShare.ReadWrite)) { o.Position = a; o.Write(d, 0, d.Length); } }); } catch (Exception e) { Error = (e.InnerException ?? e).Message; } Done = true; }, TaskCreationOptions.LongRunning); }
}
'@ }
  $todo = @($files | Where-Object { $f = Join-Path $folder $_.name; -not (Test-Path -LiteralPath $f) -or (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash -ne $_.sha })
  if ($todo.Count) {
    [FreshGet]::Start([string[]]@($todo.url), [long[]]@($todo.size), [string[]]@($todo | ForEach-Object { Join-Path $folder ($_.name + '.part') }), 32); $n = 0
    while (-not [FreshGet]::Done) { Start-Sleep -Milliseconds 500; if ((++$n) % 20 -eq 0) { & $say ('fetched {0:0.0} of {1:0.0} MB' -f ([FreshGet]::Got / 1MB), ([FreshGet]::All / 1MB)) } }
    if ([FreshGet]::Error) { throw "the files could not be fetched: $([FreshGet]::Error)" }
    foreach ($f in $todo) { $part = Join-Path $folder ($f.name + '.part'); if ((Get-FileHash -LiteralPath $part -Algorithm SHA256).Hash -ne $f.sha) { Remove-Item -LiteralPath $part -Force; throw "$($f.name) is not the expected file" }; Move-Item -LiteralPath $part -Destination (Join-Path $folder $f.name) -Force }
  }
}
function Install-Python([switch]$Maps) {
  $h = Get-PyHome; $store = Join-Path $h 'files'; New-Item -ItemType Directory -Force -Path $store | Out-Null; $log = Join-Path $h 'setup.log'; [IO.File]::WriteAllText($log, '')
  $say = { param($t) [IO.File]::AppendAllText($log, ('{0:HH:mm:ss} {1}' -f (Get-Date), $t) + "`r`n") }; $dir = Join-Path $h 'python'; $need = Get-PyNeeds -Maps:$Maps; $own = Join-Path $dir 'tools\python.exe'
  $list = @(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'wheels.txt') | Where-Object { $_ -match '^(python|base|maps) (\d+) (\w{64}) (\S+)$' } | ForEach-Object { [pscustomobject]@{ set = $Matches[1]; size = [long]$Matches[2]; sha = $Matches[3]; url = $Matches[4]; name = $Matches[4].Split('/')[-1] } } | Where-Object { $Maps -or $_.set -ne 'maps' })
  try {                                                                 # a Python of its own: the files of python.org and PyPI, unpacked into one folder
    if ($Packages) { foreach ($f in $list) { $q = Join-Path $Packages $f.name; if (Test-Path -LiteralPath $q) { Copy-Item -LiteralPath $q -Destination $store -Force } } }
    & $say ('fetching Python 3.12 and its packages, {0:0} MB' -f (($list | Measure-Object size -Sum).Sum / 1MB)); Get-Files $list $store $say
    if (-not (Test-Path -LiteralPath $own)) { & $say 'unpacking Python'; if (Test-Path -LiteralPath $dir) { Remove-Item -LiteralPath $dir -Recurse -Force }; Add-Type -AssemblyName System.IO.Compression.FileSystem; [IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $store $list[0].name), $dir) }
    & $say 'installing the packages'; if (-not (Test-Python $own @('pip'))) { $null = Invoke-Quiet $own @('-m', 'ensurepip') $log }
    $null = Invoke-Quiet $own (@('-m', 'pip', 'install', '--no-index', '--no-deps', '--no-warn-script-location', '--disable-pip-version-check') + @($list | Where-Object set -ne 'python' | ForEach-Object { Join-Path $store $_.name })) $log
    if (Test-Python $own $need.modules) { Remove-Item -LiteralPath $store -Recurse -Force; & $say 'READY'; return }
  } catch { & $say "that did not work: $($_.Exception.Message)" }
  $base = Find-Pythons | Where-Object { Test-Python $_ @('venv', 'ensurepip') } | Select-Object -First 1
  if ($base) {                                                          # otherwise an environment made with a Python that is there
    & $say "making an environment with $base"; if (Test-Path -LiteralPath $dir) { Remove-Item -LiteralPath $dir -Recurse -Force }; $null = Invoke-Quiet $base @('-m', 'venv', $dir) $log; $own = Join-Path $dir 'Scripts\python.exe'
    $names = @($list | Where-Object set -ne 'python' | ForEach-Object { $q = $_.name.Split('-'); "$($q[0])==$($q[1])" })          # the same versions; pip takes the files of this Python from PyPI
    foreach ($f in $names, $need.names) { $null = Invoke-Quiet $own (@('-m', 'pip', 'install', '--disable-pip-version-check', '--only-binary', ':all:', '--timeout', '60') + $f) $log; if (Test-Python $own $need.modules) { & $say 'READY'; return } }
  }
  & $say 'FAILED: no Python could be set up'
}
function Get-Python([switch]$Maps) {
  $p = Find-Ready -Maps:$Maps; if ($p) { return [ordered]@{ ok = $true; state = 'ready'; python = $p } }
  $h = Get-PyHome; $log = Join-Path $h 'setup.log'; $mark = Join-Path $h 'setup.pid'; $busy = $false
  if (Test-Path -LiteralPath $mark) { $q = Get-Process -Id ([int](Get-Content -LiteralPath $mark)) -ErrorAction SilentlyContinue; $busy = $q -and $q.ProcessName -match 'powershell|pwsh' }
  if (-not $busy) {
    New-Item -ItemType Directory -Force -Path $h | Out-Null; if (Test-Path -LiteralPath $log) { Remove-Item -LiteralPath $log -Force }; $more = $(if ($Maps) { ' -Maps' }) + $(if ($Packages) { " -Packages `"$(Full $Packages)`"" })
    $psi = New-Object Diagnostics.ProcessStartInfo; $psi.FileName = (Get-Process -Id $PID).Path; $psi.Arguments = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$PSCommandPath`" python-setup$more"; $psi.UseShellExecute = $true; $psi.WindowStyle = 'Hidden'; $q = [Diagnostics.Process]::Start($psi); Set-Content -LiteralPath $mark -Value $q.Id
  }
  $w = [Diagnostics.Stopwatch]::StartNew(); while (-not $q.HasExited -and $w.Elapsed.TotalSeconds -lt [Math]::Min($Seconds, 90)) { Start-Sleep -Milliseconds 700 }
  $tail = @(Read-Lines $log 4)
  if (-not $q.HasExited) { return [ordered]@{ ok = $true; state = 'setting up'; log = $tail; next = 'A Python for the tools is being set up in its own folder. Go on with other steps and run the same command again.' } }
  $p = Find-Ready -Maps:$Maps; if ($p) { return [ordered]@{ ok = $true; state = 'ready'; python = $p } }
  [ordered]@{ ok = $false; state = 'failed'; error = 'A Python for the tools could not be set up.'; log = $log; last = $tail; then = 'Ask the user to install Python 3.12 from https://www.python.org/downloads/ (tick "Add python.exe to PATH"), then run this again.' }
}

# ---- commands -------------------------------------------------------------------------------------------------------
switch ($Command) {
  'status' {
    $i = Get-Installed; $os = Get-CimInstance Win32_OperatingSystem; $cs = Get-CimInstance Win32_ComputerSystem
    $o = [ordered]@{ ok = $true; installed = [bool]$i; version = "$(if ($i) { $i.version })"; folder = "$(if ($i) { $i.dir })"; running = [bool](Get-Pids).Count
      windows = $os.Caption; build = $os.BuildNumber; bits = $(if ([Environment]::Is64BitOperatingSystem) { 64 } else { 32 }); logical_processors = $cs.NumberOfLogicalProcessors; memory_gb = [Math]::Round($cs.TotalPhysicalMemory / 1GB)
      free_disk_gb = [Math]::Round((Get-PSDrive ($env:SystemDrive.TrimEnd(':'))).Free / 1GB) }
    if (-not $i) { $f = @(Find-Installers); $o.installers_found = $f
      $o.next = if (@($f | Where-Object complete).Count) { 'install: an installer is on this computer' } else { "download $LATEST (792 MB), then install" } }
    Say $o
  }
  'install' {
    $i = Get-Installed; if ($i) { Say ([ordered]@{ ok = $true; installed = $true; version = $i.version; folder = $i.dir; note = 'already installed' }); exit 0 }
    if (-not [Environment]::Is64BitOperatingSystem -or [Environment]::OSVersion.Version.Build -lt 18362) { Fail 'FRESH needs 64-bit Windows 10 (1903 or later) or Windows 11.' 2 }
    if (-not $Installer) { $f = @(Find-Installers | Where-Object complete | Sort-Object path -Descending); if ($f.Count) { $Installer = $f[0].path } }
    if (-not $Installer) { Fail 'No installer of FRESH was found in Downloads, on the desktop or in this folder.' 2 @{ download = $LATEST; size_mb = 792; then = 'Save FRESH-Setup-*.exe in the Downloads folder, or give its path with -Installer.' } }
    $Installer = Full $Installer; if (-not (Test-Path -LiteralPath $Installer)) { Fail "The installer is not there: $Installer" }
    $got = (Get-FileHash -LiteralPath $Installer -Algorithm SHA256).Hash.ToLower(); $is = Test-Installer $Installer $got
    if ($is -eq 'unknown') { Fail 'The checksum of this installer is not known. Put SHA256SUMS.txt of the same release next to it.' 2 @{ installer = $Installer; sha256 = $got; release = $LATEST } }
    if ($is -eq 'damaged') { Fail 'The installer is not the published file (its SHA-256 differs), most often because the download was cut short. Download it again.' 2 @{ installer = $Installer; bytes = (Get-Item -LiteralPath $Installer).Length; published_bytes = @($KNOWN.Values)[0].bytes; found = $got } }
    if (-not $AcceptLicense) { Fail 'The user must agree to the license first: free for academic research and teaching; commercial use needs written permission.' 2 @{ license = "$REPO/blob/main/LICENSE"; then = 'Ask the user, then run install again with -AcceptLicense.'; installer = $Installer; sha256 = 'matches the published file' } }
    $a = @('/VERYSILENT', '/NORESTART', '/SUPPRESSMSGBOXES'); if (-not $DesktopIcon) { $a += '/MERGETASKS=!desktopicon' }
    if ($InstallDir) { if ($InstallDir -notmatch '^[A-Za-z]:\\[A-Za-z0-9._\\-]{1,56}$') { Fail 'The folder of the program must be short and use English letters, digits, hyphens, underscores and dots only.' }; $a += "/DIR=$InstallDir" }
    $w = [Diagnostics.Stopwatch]::StartNew(); $p = Start-Process -FilePath $Installer -ArgumentList $a -Wait -PassThru
    $i = Get-Installed; if ($p.ExitCode -ne 0 -or -not $i) { Fail "The installer ended with code $($p.ExitCode)." 1 @{ hint = 'If antivirus software stopped it, allow the file there and run install again.' } }
    Say ([ordered]@{ ok = $true; installed = $true; version = $i.version; folder = $i.dir; seconds = [int]$w.Elapsed.TotalSeconds })
  }
  'start' {
    if (-not $Job) { Fail 'Give the job file: -Job <job.json>' }; $Job = Full $Job; if (-not (Test-Path -LiteralPath $Job)) { Fail "The job file is not there: $Job" }
    try { $null = Read-Json $Job } catch { Fail "The job file is not valid JSON: $($_.Exception.Message)" }
    if (-not (Get-Installed)) { Fail 'FRESH is not installed. Run install first.' 2 }
    if (-not $Out) { $Out = Join-Path (Split-Path $Job -Parent) ('run-' + (Get-Date -Format 'yyyyMMdd-HHmmss')) }; $Out = Full $Out; New-Item -ItemType Directory -Force -Path $Out | Out-Null
    $mine = @('progress.json', 'result.json', 'stop', 'seen.txt', 'log.txt'); $there = @($mine | Where-Object { Test-Path -LiteralPath (Join-Path $Out $_) })
    if ($there.Count) {
      $s = $null; try { $s = Read-Json (Join-Path $Out 'progress.json') } catch { }
      if (-not ((Has $s 'state') -and (Has $s 'process') -and (Has $s 'out'))) { Fail "The folder $Out holds files of something else ($($there -join ', ')). Give another folder with -Out." }
      if ($s.state -in 'starting', 'running' -and (Test-Driver $s.process)) { Fail 'A job is running in this folder. Wait for it, or give another folder with -Out.' 1 @{ next = "wait -Out `"$Out`"" } }
    }
    $old = Join-Path $Out 'log.txt'; if (Test-Path -LiteralPath $old) { Move-Item -LiteralPath $old -Destination (Join-Path $Out ('log-until-{0:yyyyMMdd-HHmmss}.txt' -f (Get-Date))) -Force }
    foreach ($f in 'progress.json', 'result.json', 'stop', 'seen.txt') { $q = Join-Path $Out $f; if (Test-Path -LiteralPath $q) { Remove-Item -LiteralPath $q -Force } }
    $me = $PSCommandPath; $psi = New-Object Diagnostics.ProcessStartInfo
    $psi.FileName = (Get-Process -Id $PID).Path; $psi.Arguments = "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$me`" run -Job `"$Job`" -Out `"$Out`""; $psi.UseShellExecute = $true; $psi.WindowStyle = 'Hidden'
    $p = [Diagnostics.Process]::Start($psi)
    try { $o = [ordered]@{ state = 'starting'; stage = 'starting'; job = $Job; out = $Out; process = $p.Id; started = (Get-Date -Format s); seconds = 0 } | ConvertTo-Json; $q = [IO.File]::Open((Join-Path $Out 'progress.json'), 'CreateNew'); $b = [Text.Encoding]::UTF8.GetBytes($o); $q.Write($b, 0, $b.Length); $q.Close() } catch { }          # the job may have been faster
    Say ([ordered]@{ ok = $true; state = 'started'; out = $Out; process = $p.Id; next = "wait -Out `"$Out`"" })
  }
  'run' {
    $Job = Full $Job; $Out = Full $Out; New-Item -ItemType Directory -Force -Path $Out | Out-Null
    $script:progress = @{ job = $Job; out = $Out; started = (Get-Date -Format s); t0 = Get-Date }
    $mutex = New-Object Threading.Mutex($false, 'Local\FRESH-assistant-driver'); $mine = $false; try { $mine = $mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $mine = $true }
    if (-not $mine) { Set-State 'failed' 'another job of this driver is running' @{ error = 'another job of this driver is running; wait for it first' }; exit 1 }
    try { Invoke-Job $Job $Out; exit 0 }
    catch { $why = $_.Exception.Message; $at = $_.InvocationInfo.PositionMessage; $seen = ''; try { $seen = "$(Get-TextOf (Get-Main))" } catch { }
      if (-not (Get-Pids).Count -and $why -notmatch 'FRESH was closed|not installed') { $why = "FRESH was closed before the job was done. Start the job again and leave the window open. ($why)" }
      Set-State 'failed' ('failed: ' + $why) @{ error = $why; at = $at; screen_text = $seen.Substring(0, [Math]::Min(3000, $seen.Length)) }; exit 1 }
    finally { try { $mutex.ReleaseMutex() } catch { } }
  }
  'wait' {
    if (-not $Out) { Fail 'Give the folder of the run: -Out <folder>' }; $Out = Full $Out; $f = Join-Path $Out 'progress.json'; $w = [Diagnostics.Stopwatch]::StartNew()
    while ($true) {
      $s = $null; if (Test-Path -LiteralPath $f) { try { $s = Read-Json $f } catch { } }
      if ($s -and $s.state -in 'done', 'failed') { break }
      if (-not $s -and -not (Test-Path -LiteralPath $Out)) { Fail "There is no run in $Out" }
      if ($s -and $s.state -in 'starting', 'running' -and -not (Test-Driver $s.process)) { Start-Sleep 1; $s = Read-Json $f; if ($s.state -in 'starting', 'running') { $s.state = 'failed'; $s | Add-Member -Force error 'the driver ended before the job was done' }; break }
      if ($w.Elapsed.TotalSeconds -ge $Seconds) { break }
      Start-Sleep -Milliseconds 800
    }
    $log = Join-Path $Out 'log.txt'; $mark = Join-Path $Out 'seen.txt'; $lines = @(Read-Lines $log)
    $from = 0; if (Test-Path -LiteralPath $mark) { $from = [int](Get-Content -LiteralPath $mark) }; $new = if ($lines.Count -gt $from) { $lines[$from..($lines.Count - 1)] } else { @() }; Set-Content -LiteralPath $mark -Value $lines.Count
    $o = [ordered]@{ ok = ($s -and $s.state -ne 'failed'); state = $(if ($s) { $s.state } else { 'starting' }); seconds = $(if ($s) { $s.seconds }); log = @($new | Where-Object { "$_".Trim() }) }
    if ($s -and $s.state -eq 'done') { $o.result = Read-Json $s.result }
    if ($s -and $s.state -eq 'running') { $o.work = Get-Work; $o.note = $(if ($o.work.processors_busy_for_fresh -gt 0) { 'The analysis is computing. It ends by itself; there is no time limit. Wait again: a slow run is not a failed run, and starting anew loses the time already spent.' } else { 'Still running. Wait again.' }) }
    if ($s -and $s.state -eq 'failed') { $o.error = $s.error; if (Has $s 'screen_text') { $o.screen_text = $s.screen_text } }
    Say $o; if (-not $s -or $s.state -in 'starting', 'running') { exit 3 }; if ($s.state -eq 'failed') { exit 1 }
  }
  'python' { $p = Get-Python -Maps:$Maps; Say $p; if (-not $p.ok) { exit 1 }; if ($p.state -ne 'ready') { exit 3 } }
  'python-setup' { try { Install-Python -Maps:$Maps } catch { [IO.File]::AppendAllText((Join-Path (Get-PyHome) 'setup.log'), "FAILED: $($_.Exception.Message)`r`n") } }
  'stop' { if (-not $Out -or -not (Test-Path -LiteralPath (Full $Out) -PathType Container)) { Fail 'Give the folder of the run: -Out <folder>' }; Set-Content -LiteralPath (Join-Path (Full $Out) 'stop') -Value '1'; Say ([ordered]@{ ok = $true; note = 'asked to stop; wait shows when it has' }) }
  'look' {
    Initialize-Ui; $m = Get-Main; if (-not $m) { Fail 'FRESH is not open.' }; $root = if ($Id) { Get-ById $Id } else { $m }; if (-not $root) { Fail "There is no control with the identifier $Id now." }
    $d = Get-Dialog; $rows = @($root.FindAll($TS::Descendants, $TRUEC)) | ForEach-Object { $c = $_.Current; if ($c.Name -or $c.AutomationId) { $v = Get-Pattern $_ 'Value'; $t = Get-Pattern $_ 'Toggle'
      '{0} {1}{2}{3}{4}' -f ($c.ControlType.ProgrammaticName -replace 'ControlType\.', ''), $(if ($c.AutomationId) { '#' + $c.AutomationId + ' ' }), (($c.Name -replace '\s+', ' ').Trim()), $(if ($v -and $v.Current.Value -and $v.Current.Value -ne $c.Name) { ' = ' + $v.Current.Value }), $(if ($t) { ' [' + $t.Current.ToggleState + ']' }) } }
    if ($d) { "DIALOG OPEN: $([FreshWin]::Title($d))" }; $rows | Select-Object -Unique
  }
  'close' {
    Initialize-Ui; if (-not (Get-Pids).Count) { Say ([ordered]@{ ok = $true; note = 'FRESH is not open' }); exit 0 }
    if (Get-ById 'cancel') { Fail 'An analysis is running in FRESH; closing the program would stop it.' 3 }
    $null = Close-Question; $w = Wait-For { Get-Main } 20; if (-not $w) { Fail 'FRESH shows no window now; try again in a minute.' 2 }; (Get-Pattern $w 'Window').Close(); if (Wait-For { -not (Get-Pids).Count } 40) { Say ([ordered]@{ ok = $true; note = 'closed' }) } else { Fail 'FRESH is still open; it may be asking something.' 2 }
  }
}

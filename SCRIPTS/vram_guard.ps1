<#
 VRAM sampler with a safety stop (Windows PowerShell; uses the built-in GPU performance counters).

 Every 2 seconds it records the highest dedicated GPU memory in use on any adapter. If that goes above the limit it
 writes a flag file and stops ONLY the sandbox Ollama process whose PID you pass in (and only if that process is an
 Ollama process). The main Ollama install is never touched.

 usage:
   powershell -File vram_guard.ps1 -OutDir <log folder> -ServerPid <sandbox ollama pid> [-LimitGB 22.0] [-Tag run1]

 Notes
  - Dedicated usage includes the desktop (about 1.3 GB idle on the test machine), so pick the limit from a
    measured idle baseline, not from the card's headline size.
  - The limit was 21 GB at first and was raised to 22 GB for round 4 on my call. Gemma 4 31B peaked at
    22.26 GB in round 3, so it would have tripped a 22 GB guard.
  - A guard like this protects an unattended run from a crash that needs a reboot. It is not a substitute for a
    stress test run with a person present (see RESULTS/pending-stress-test-31b.md).
#>
param(
  [Parameter(Mandatory=$true)][string]$OutDir,
  [Parameter(Mandatory=$true)][int]$ServerPid,
  [double]$LimitGB = 22.0,
  [string]$Tag = "run"
)
$csv  = Join-Path $OutDir "vram-$Tag.csv"
$flag = Join-Path $OutDir "STOP-VRAM.flag"
"time,max_dedicated_gb,shared_gb" | Set-Content $csv
while ($true) {
  try {
    $c   = (Get-Counter '\GPU Adapter Memory(*)\Dedicated Usage','\GPU Adapter Memory(*)\Shared Usage' -ErrorAction Stop).CounterSamples
    $ded = ($c | Where-Object { $_.Path -match 'dedicated usage' } | Measure-Object CookedValue -Maximum).Maximum / 1GB
    $sh  = ($c | Where-Object { $_.Path -match 'shared usage' }    | Measure-Object CookedValue -Maximum).Maximum / 1GB
    "{0},{1:N2},{2:N2}" -f (Get-Date -Format s), $ded, $sh | Add-Content $csv
    if ($ded -gt $LimitGB) {
      "{0} VRAM {1:N2} GB > {2} GB limit" -f (Get-Date -Format s), $ded, $LimitGB | Set-Content $flag
      $p = Get-Process -Id $ServerPid -ErrorAction SilentlyContinue
      if ($p -and $p.ProcessName -like "ollama*") {
        Stop-Process -Id $ServerPid -Force
        "{0} guard stopped sandbox pid {1}" -f (Get-Date -Format s), $ServerPid | Add-Content $flag
      } else {
        "{0} pid {1} is not an ollama process; nothing stopped" -f (Get-Date -Format s), $ServerPid | Add-Content $flag
      }
      break
    }
  } catch { "{0},err" -f (Get-Date -Format s) | Add-Content $csv }
  Start-Sleep 2
}

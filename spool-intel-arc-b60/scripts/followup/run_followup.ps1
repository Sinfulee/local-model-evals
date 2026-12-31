param([switch]$Hidden)
# Spool B60 follow-up orchestrator. Separate from run_spool_b60.ps1; never touches the original run folder.
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$Root=(Split-Path -Parent $PSScriptRoot)
if($Root -notmatch '^([A-Za-z]):\\(.*)$'){throw 'Place this folder on a local Windows drive.'}
$Linux='/mnt/'+$Matches[1].ToLowerInvariant()+'/'+$Matches[2].Replace('\','/')
if($Root -match '\s'){throw 'Use a folder path without spaces.'}
$FDir="$Root\followup"
$LFDir="$Linux/followup"
$StatusFile="$Root\results\followup-current.json"
if(-not $Hidden){
 $si=New-Object Diagnostics.ProcessStartInfo
 $si.FileName='powershell.exe'
 $si.Arguments='-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File "'+$PSCommandPath+'" -Hidden'
 $si.UseShellExecute=$false;$si.CreateNoWindow=$true;$si.WindowStyle=[Diagnostics.ProcessWindowStyle]::Hidden
 $child=[Diagnostics.Process]::Start($si)
 Write-Output "Started hidden follow-up process $($child.Id)."
 exit 0
}

$stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$Run="$Root\results\followup-$stamp"
$LRun="$Linux/results/followup-$stamp"
$script:Servers=New-Object System.Collections.ArrayList
$script:Client=$null;$script:ClientPidFile=$null;$script:Bridge=$null;$script:Proxy=$null
$script:Stage='startup';$script:Status='running'
$script:LastGpu=[datetime]::MinValue;$script:LastEventCheck=[datetime]::MinValue;$script:LastStatus=[datetime]::MinValue
$script:Started=Get-Date;$script:MonitorErrors=0;$script:Seq=0
$WinPython=(Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source)
if(-not $WinPython){throw 'Add Python 3.12 to PATH as python.exe.'}
$Exe="$Root\llama-b13774-sycl\llama-server.exe"
$Model2B="$Root\models\Qwen3.5-2B-Q4_K_M.gguf"
$Alias2B='Qwen/Qwen3.5-2B'
$MaxAgents=1200
$MinFreeRamGB=4.0
$mutex=New-Object System.Threading.Mutex($false,'Local\SpoolB60Followup')
$locked=$false

function Start-Hidden([string]$exe,[string[]]$arguments,[string]$logBase,[string]$workDir=$Root) {
 $quoted=@(foreach($a in $arguments){ if($a -match '[\s"]'){'"'+$a.Replace('"','\"')+'"'}else{$a} })
 $p=Start-Process -FilePath $exe -ArgumentList ($quoted -join ' ') -WorkingDirectory $workDir -WindowStyle Hidden -PassThru -RedirectStandardOutput "$logBase.out.log" -RedirectStandardError "$logBase.err.log"
 $null=$p.Handle
 return $p
}
function Stop-Owned($p) {
 if($null -eq $p){return}
 try { if(-not $p.HasExited){ $null=Start-Process -FilePath "$env:SystemRoot\System32\taskkill.exe" -ArgumentList "/PID $($p.Id) /T /F" -WindowStyle Hidden -PassThru -Wait } } catch {}
}
function Run-Short([string]$exe,[string[]]$arguments,[int]$seconds=30) {
 $script:Seq++
 $base="$Run\tmp-$($script:Seq)"
 $p=Start-Hidden $exe $arguments $base
 if(-not $p.WaitForExit($seconds*1000)){Stop-Owned $p;throw "Command timed out: $exe"}
 $o=[IO.File]::ReadAllText("$base.out.log").Replace([string][char]0,'')
 $e=[IO.File]::ReadAllText("$base.err.log").Replace([string][char]0,'')
 Remove-Item -LiteralPath "$base.out.log","$base.err.log" -Force -ErrorAction SilentlyContinue
 return [pscustomobject]@{Code=$p.ExitCode;Out=$o;Err=$e}
}
function Write-JsonLine([string]$file,$obj) {
 [IO.File]::AppendAllText($file,(($obj|ConvertTo-Json -Compress -Depth 8)+[Environment]::NewLine),(New-Object Text.UTF8Encoding($false)))
}
function Event([string]$kind,[string]$message) {
 if(Test-Path $Run){Write-JsonLine "$Run\events.jsonl" @{time=(Get-Date).ToString('o');event=$kind;stage=$script:Stage;message=$message}}
}
function Write-Status {
 $prog=$null
 if(Test-Path "$Run\progress.json"){ try {$prog=Get-Content -Raw "$Run\progress.json" | ConvertFrom-Json} catch {} }
 $obj=[ordered]@{run=$Run;status=$script:Status;stage=$script:Stage;pid=$PID;started=$script:Started.ToString('o');time=(Get-Date).ToString('o');heartbeat=(Get-Date).ToString('o');progress=$prog;progress_file="$Run\progress.json";summary="$Run\SUMMARY.md"}
 $tmp="$StatusFile.tmp"
 [IO.File]::WriteAllText($tmp,($obj|ConvertTo-Json -Depth 6))
 Move-Item -LiteralPath $tmp -Destination $StatusFile -Force
 $script:LastStatus=Get-Date
}
function Set-Stage([string]$s) { $script:Stage=$s; Event 'stage' $s; Write-Status }
function Get-GpuMemory {
 $c=Get-Counter '\GPU Adapter Memory(*)\Dedicated Usage' -ErrorAction Stop
 $ded=0.0
 foreach($s in $c.CounterSamples){$ded=[Math]::Max($ded,[double]$s.CookedValue)}
 return $ded/1GB
}
function Get-FreeRamGB { return [double](Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB }
function Watch {
 $now=Get-Date
 if(($now-$script:LastGpu).TotalSeconds -ge 2){
   $script:LastGpu=$now
   $g=$null;$ram=$null
   try { $g=Get-GpuMemory; $ram=Get-FreeRamGB; $script:MonitorErrors=0 } catch {
     $script:MonitorErrors++
     if($script:MonitorErrors -ge 5){throw "SAFETY ABORT: GPU/RAM monitoring failed repeatedly: $($_.Exception.Message)"}
   }
   if($null -ne $g){
     Write-JsonLine "$Run\gpu.jsonl" @{time=$now.ToString('o');stage=$script:Stage;dedicated_gb=[math]::Round($g,4);free_ram_gb=[math]::Round($ram,2)}
     if($g -gt 22){throw ("SAFETY ABORT: GPU dedicated memory reached {0:N2} GB, above 22 GB." -f $g)}
     if($ram -lt $MinFreeRamGB){throw ("SAFETY ABORT: free system RAM fell to {0:N2} GB." -f $ram)}
   }
 }
 if(($now-$script:LastEventCheck).TotalSeconds -ge 8){
   $since=$script:LastEventCheck
   if($since -eq [datetime]::MinValue){$since=$script:Started}
   $script:LastEventCheck=$now
   $events=@()
   foreach($ln in 'System','Application'){
     try { $events+=@(Get-WinEvent -FilterHashtable @{LogName=$ln;StartTime=$since.AddSeconds(-2);Level=1,2,3} -ErrorAction Stop) } catch {
       if($_.FullyQualifiedErrorId -notmatch 'NoMatchingEventsFound'){ Event 'monitor_warning' ("Could not read $ln event log: "+$_.Exception.Message) }
     }
   }
   foreach($e in $events){
     $prov=[string]$e.ProviderName; $msg=[string]$e.Message
     if($prov -match '(?i)display|dxgkrnl|igfx|igdk|intel.*graphics|nvlddmkm|amdkmd|amdwddmg|LiveKernel' -or ($e.Id -eq 4101) -or
        ($prov -match 'Windows Error Reporting' -and $msg -match 'LiveKernelEvent') -or ($prov -match 'Intel' -and $msg -match '(?i)graphics|display|gpu|driver')) {
       throw ("SAFETY ABORT: display-driver event: $prov ID $($e.Id): "+($msg -replace '[\r\n]+',' '))
     }
   }
   $active=@($script:Servers | ForEach-Object {$_.Process.Id})
   foreach($p in @(Get-CimInstance Win32_Process | Where-Object {$_.Name -match '^(llama.*|ollama.*)\.exe$' -or ($_.Name -match '^python' -and [string]$_.CommandLine -match 'phaseattn')})){
      if($active -contains [int]$p.ProcessId){continue}
      $c=[string]$p.CommandLine
      if($c -match 'phaseattn' -or $p.Name -match '^llama-(server|cli|bench)' -or ($p.Name -match '^ollama' -and $c -match '\brunner\b')){
         throw "CONFLICT: Another GPU process started during the follow-up: $($p.Name) PID $($p.ProcessId)."
      }
   }
 }
 if(($now-$script:LastStatus).TotalSeconds -ge 30){Write-Status}
}
function Get-Conflicts {
 $conflicts=New-Object System.Collections.ArrayList
 foreach($p in @(Get-CimInstance Win32_Process)) {
  $c=[string]$p.CommandLine; $n=[string]$p.Name
  $bad=$false
  if($n -match '^(llama-server|llama-cli|llama-bench|llama-run|ollama_llama|ollama-runner|sd-cli|whisper-server)\.exe$'){$bad=$true}
  if($n -match '^ollama.*\.exe$' -and $c -match '\b(run|runner)\b'){$bad=$true}
  if($n -match '^python' -and $c -match 'phaseattn|photonic|comfyui|spool_runner\.py|followup_runner\.py'){$bad=$true}
  if($bad){[void]$conflicts.Add("$n PID $($p.ProcessId)")}
 }
 return @($conflicts.ToArray())
}
function Clear-Env {
 foreach($name in @([Environment]::GetEnvironmentVariables('Process').Keys)){
   if($name -match '^(LLAMA_ARG_|GGML_|SPOOL_)' -or $name -in @('OPENROUTER_API_KEY','VLLM_API_KEY','HF_TOKEN','HUGGING_FACE_HUB_TOKEN','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','WSLENV')){
     [Environment]::SetEnvironmentVariable($name,$null,'Process')
   }
 }
 $env:TEMP="$Root\tmp";$env:TMP="$Root\tmp"
}
function To-Linux([string]$p) {
 if($p.StartsWith($Root+'\',[StringComparison]::OrdinalIgnoreCase)){return $Linux+$p.Substring($Root.Length).Replace('\','/')}
 throw 'Path is outside the working directory.'
}
function Stop-Client {
 if($script:ClientPidFile){
   try { $r=Run-Short 'wsl.exe' @('-d','Ubuntu','--exec','bash',"$LFDir/stop_step_followup.sh",(To-Linux $script:ClientPidFile)) 20 } catch {Event 'monitor_warning' ("WSL cleanup: "+$_.Exception.Message)}
   $script:ClientPidFile=$null
 }
 Stop-Owned $script:Client
 $script:Client=$null
}
function Stop-Servers {
 foreach($s in @($script:Servers)){Stop-Owned $s.Process}
 $script:Servers.Clear()
 Start-Sleep -Seconds 3
}
function Stop-Proxy { if($script:Proxy){Stop-Owned $script:Proxy; $script:Proxy=$null} }
function Start-2B([int]$port,[int]$slots,[int]$perSlot=2048) {
 Watch
 if(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue){throw "Port $port is already in use."}
 $script:Seq++
 $base="$Run\servers\server-$($script:Seq)-2B-p$port-s$slots"
 $a=@('-m',$Model2B,'--host','127.0.0.1','--port',"$port",'--alias',$Alias2B,'-ngl','99','--parallel',"$slots",'--ctx-size',"$($slots*$perSlot)",
      '--no-kv-unified','--reasoning','off','--cache-ram','256','--offline','--no-webui','--log-colors','off','--device','SYCL0')
 Write-JsonLine "$Run\commands.jsonl" @{time=(Get-Date).ToString('o');exe=$Exe;args=$a}
 $p=Start-Hidden $Exe $a $base (Split-Path $Exe)
 [void]$script:Servers.Add([pscustomobject]@{Process=$p;Port=$port;Log=$base})
 $deadline=(Get-Date).AddSeconds(180)
 while((Get-Date) -lt $deadline){
   Watch
   if($p.HasExited){throw "SERVER: 2B server on port $port exited with code $($p.ExitCode) during startup. See $base.err.log"}
   try {
      $health=Invoke-RestMethod -UseBasicParsing -Uri "http://127.0.0.1:$port/health" -TimeoutSec 2
      if($health.status -eq 'ok'){
        foreach($l in @(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)){if($l.LocalAddress -notin @('127.0.0.1','::1')){throw "SAFETY ABORT: server on port $port is not bound only to loopback."}}
        return
      }
   } catch { if($_.Exception.Message -match 'SAFETY ABORT'){throw} }
   Start-Sleep -Milliseconds 1000
 }
 throw "SERVER: 2B server on port $port did not become ready within 180 seconds."
}
function Start-Proxy {
 New-Item -ItemType Directory -Force "$Run\deepseek" | Out-Null
 if(Get-NetTCPConnection -State Listen -LocalPort 18401 -ErrorAction SilentlyContinue){throw "Port 18401 is already in use."}
 if(-not $script:ApiKey){throw 'Set the OPENROUTER_API_KEY environment variable before starting the follow-up.'}
 try {
  $env:OPENROUTER_API_KEY=$script:ApiKey
  $script:Proxy=Start-Hidden $WinPython @('-u',"$FDir\or_proxy.py","$Run\deepseek",'18401') "$Run\deepseek\proxy"
 } finally { [Environment]::SetEnvironmentVariable('OPENROUTER_API_KEY',$null,'Process') }
 $deadline=(Get-Date).AddSeconds(30)
 while((Get-Date) -lt $deadline){
   if($script:Proxy.HasExited){throw "PROXY: OpenRouter ledger proxy exited with code $($script:Proxy.ExitCode)."}
   try { $h=Invoke-RestMethod -UseBasicParsing -Uri 'http://127.0.0.1:18401/health' -TimeoutSec 2; if($h.status -eq 'ok'){
     foreach($l in @(Get-NetTCPConnection -State Listen -LocalPort 18401 -ErrorAction SilentlyContinue)){if($l.LocalAddress -notin @('127.0.0.1','::1')){throw "SAFETY ABORT: proxy not bound only to loopback."}}
     return } } catch { if($_.Exception.Message -match 'SAFETY ABORT'){throw} }
   Start-Sleep -Milliseconds 500
 }
 throw 'PROXY: OpenRouter ledger proxy did not start.'
}
function Ensure-Bridge {
 if($script:Bridge -and -not $script:Bridge.HasExited){return}
 New-Item -ItemType Directory -Force "$Run\network" | Out-Null
 $script:Bridge=Start-Hidden $WinPython @('-u',"$Root\bridge.py",'windows') "$Run\network\bridge"
 $deadline=(Get-Date).AddSeconds(30)
 while((Get-Date) -lt $deadline){
   if($script:Bridge.HasExited){throw "NETWORK: WSL loopback bridge exited. See $Run\network."}
   $ready=Run-Short 'wsl.exe' @('-d','Ubuntu','--exec',"$Linux/venv/bin/python",'-c','import socket; [socket.create_connection((chr(49)+chr(50)+chr(55)+chr(46)+chr(48)+chr(46)+chr(48)+chr(46)+chr(49),p),timeout=1).close() for p in (18410,18411,18412)]') 15
   if($ready.Code -eq 0){ Event 'network' 'WSL reaches the Windows loopback servers through the local bridge.'; return }
   Start-Sleep -Milliseconds 500
 }
 throw 'NETWORK: WSL loopback bridge did not start.'
}
function Invoke-Runner([string]$name,[string[]]$arguments,[int]$inflight,[int]$timeout) {
 $pf="$Run\client.pid"
 $logBase="$Run\logs\$name"
 $a=@('-d','Ubuntu','--exec','setsid','--wait','bash',"$LFDir/run_step_followup.sh",(To-Linux $pf),"$inflight",'--progress',"$LRun/progress.json")+$arguments
 Write-JsonLine "$Run\commands.jsonl" @{time=(Get-Date).ToString('o');stage=$script:Stage;wsl_args=$a}
 $script:ClientPidFile=$pf
 $script:Client=Start-Hidden 'wsl.exe' $a $logBase
 $deadline=(Get-Date).AddSeconds($timeout)
 try {
  while(-not $script:Client.HasExited){
    Watch
    if((Get-Date) -gt $deadline){Event 'error' "Step timed out: $script:Stage";return 124}
    $dead=@($script:Servers | Where-Object {$_.Process.HasExited})
    if($dead.Count -gt 0){throw "SAFETY ABORT: model server on port $($dead[0].Port) crashed during $script:Stage."}
    if($script:Proxy -and $script:Proxy.HasExited){Event 'error' "Ledger proxy exited during $script:Stage";return 126}
    if($script:Bridge.HasExited){throw "NETWORK: bridge exited during $script:Stage."}
    Start-Sleep -Milliseconds 700
  }
  $script:Client.WaitForExit()
  $code=$script:Client.ExitCode
  Remove-Item -LiteralPath $pf -Force -ErrorAction SilentlyContinue
  $script:ClientPidFile=$null;$script:Client=$null
  Watch
  Event 'step_result' "$name exit=$code"
  return $code
 } finally { if($script:Client){Stop-Client} }
}
function Run-Step([string]$stage,[string]$name,[string[]]$arguments,[int]$inflight,[int]$timeout) {
 Set-Stage $stage
 $code=Invoke-Runner $name $arguments $inflight $timeout
 if($code -ne 0){Event 'error' "$stage ended with exit code $code; continuing with the next stage."}
}
function EP([int]$count){ return ((@(18410,18411,18412)[0..($count-1)] | ForEach-Object {"http://127.0.0.1:$_/v1"}) -join ',') }

$exitCode=0
try {
 try {$locked=$mutex.WaitOne(0)} catch [System.Threading.AbandonedMutexException] {$locked=$true}
 if(-not $locked){throw 'CONFLICT: Another follow-up run is already active.'}
 $orig=New-Object System.Threading.Mutex($false,'Local\SpoolB60Run')
 $origFree=$false
 try {$origFree=$orig.WaitOne(0)} catch [System.Threading.AbandonedMutexException] {$origFree=$true}
 if(-not $origFree){throw 'CONFLICT: The original Spool run is still active.'}
 $orig.ReleaseMutex()
 $script:ApiKey=$env:OPENROUTER_API_KEY
 Clear-Env
 New-Item -ItemType Directory -Force $Run,"$Run\servers","$Run\logs","$Run\teams","$Run\capacity","$Run\deepseek","$Root\tmp" | Out-Null
 Copy-Item -LiteralPath "$Root\quality-questions.jsonl" -Destination "$Run\quality-questions.jsonl"
 Set-Stage 'preflight'
 $c=@(Get-Conflicts)
 if($c.Count){throw ("CONFLICT: other GPU work is running: "+($c -join ' ; '))}
 $g=Get-GpuMemory
 Event 'note' ("Before start: {0:N2} GB dedicated GPU memory in use, {1:N1} GB free RAM." -f $g,(Get-FreeRamGB))
 if($g -gt 4){throw ("CONFLICT: {0:N2} GB of GPU memory is already in use." -f $g)}
 foreach($port in 18400,18401,18402){
   if(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue){throw "Port $port is already in use on Windows."}
 }
 Ensure-Bridge
 $Q="$LRun/quality-questions.jsonl"
 Event 'note' 'Repeats reduced to keep the local work bounded: capacity probes use 1 repeat (original used 3); parallel-team runs use 30-48 team questions per team count; copy comparisons only at 8 and 24 teams; 0.6B and 9B are not retested.'

 # (d) Parallel teams
 Stop-Servers; Start-2B 18400 32
 Run-Step 'd/teams-1x32' 'teams-single' @('teams','--out',"$LRun/teams",'--questions',$Q,'--endpoints',(EP 1),'--slots','32','--teams','2,4,8,12,18,24','--label','1server') 32 9000
 Stop-Servers; Start-2B 18400 32; Start-2B 18401 32
 Run-Step 'd/teams-2x32' 'teams-2copies' @('teams','--out',"$LRun/teams",'--questions',$Q,'--endpoints',(EP 2),'--slots','32','--teams','8','--label','2servers') 64 3600
 Stop-Servers; Start-2B 18400 32; Start-2B 18401 32; Start-2B 18402 32
 Run-Step 'd/teams-3x32' 'teams-3copies' @('teams','--out',"$LRun/teams",'--questions',$Q,'--endpoints',(EP 3),'--slots','32','--teams','8,24','--label','3servers') 96 5400

 # (a) single-server ceiling between 300 and 600 (6-min pass), each probe also given 12 min for (c)
 Stop-Servers; Start-2B 18400 32
 Run-Step 'a/capacity-1x32' 'capacity-single' @('capacity','--out',"$LRun/capacity",'--endpoints',(EP 1),'--slots','32','--label','a-1server','--low','300','--high','600','--probes','3','--resolution','40') 32 3600

 # (b)+(c) multiple copies at 600 / 900 / 1200 agents (hard maximum 1200)
 Stop-Servers; Start-2B 18400 32; Start-2B 18401 32
 Run-Step 'b/capacity-2x32' 'capacity-2copies' @('capacity','--out',"$LRun/capacity",'--endpoints',(EP 2),'--slots','32','--label','b-2servers','--sizes','600') 64 2400
 Stop-Servers; Start-2B 18400 32; Start-2B 18401 32; Start-2B 18402 32
 Run-Step 'b/capacity-3x32' 'capacity-3copies' @('capacity','--out',"$LRun/capacity",'--endpoints',(EP 3),'--slots','32','--label','b-3servers','--sizes','900,1200') 96 3600

 # (e) DeepSeek + swarm cost test: 2B on 18400, ledger proxy on 18401
 Stop-Servers; Start-2B 18400 32; Start-Proxy
 Run-Step 'e/deepseek' 'deepseek' @('deepseek','--out',"$LRun/deepseek",'--questions',$Q,'--slots','32','--api-concurrency','16','--core-cap','7','--max-cap','13') 32 14400
 Stop-Proxy; Stop-Servers
 $errors=@(Get-Content "$Run\events.jsonl" | Where-Object {$_ -match '"event":"error"'})
 if($errors.Count){$script:Status='completed with recorded errors'}else{$script:Status='completed'}
} catch {
 $msg=$_.Exception.Message
 $exitCode=1
 if($msg -like 'SAFETY ABORT:*'){$script:Status='aborted'}elseif($msg -like 'CONFLICT:*'){$script:Status='blocked'}else{$script:Status='failed'}
 Event 'abort' $msg
} finally {
 try {Stop-Client} catch {}
 try {Stop-Proxy} catch {}
 try {Stop-Servers} catch {}
 try {Stop-Owned $script:Bridge} catch {}
 $script:Stage='finished'
 try { $r=Run-Short $WinPython @("$FDir\summarize_followup.py",$Run,$script:Status) 120; if($r.Code -ne 0){Event 'summary_error' ($r.Err)} } catch {Event 'summary_error' $_.Exception.Message}
 Write-Status
 if($locked){try{$mutex.ReleaseMutex()}catch{}}
}
exit $exitCode

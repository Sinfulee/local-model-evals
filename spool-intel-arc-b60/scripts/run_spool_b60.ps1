param(
 [ValidateRange(1,128)][int]$ParallelSlots=4,
 [switch]$CheckOnly,
 [switch]$Hidden
)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$Root=$PSScriptRoot
if($Root -notmatch '^([A-Za-z]):\\(.*)$'){throw 'Place this folder on a local Windows drive.'}
$Linux='/mnt/'+$Matches[1].ToLowerInvariant()+'/'+$Matches[2].Replace('\','/')
if($Root -match '\s'){throw 'Use a folder path without spaces.'}

if(-not $Hidden) {
 $args2='-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File ' + $PSCommandPath + ' -ParallelSlots ' + $ParallelSlots + ' -Hidden'
 if($CheckOnly){$args2+=' -CheckOnly'}
 $si=New-Object Diagnostics.ProcessStartInfo
 $si.FileName='powershell.exe';$si.Arguments=$args2;$si.UseShellExecute=$false;$si.CreateNoWindow=$true
 $si.WindowStyle=[Diagnostics.ProcessWindowStyle]::Hidden
 $child=[Diagnostics.Process]::Start($si)
 Write-Output "Started hidden Spool process $($child.Id)."
 if($CheckOnly){$child.WaitForExit();exit $child.ExitCode}
 exit 0
}

$stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$Run="$Root\results\$stamp"
$LRun="$Linux/results/$stamp"
$script:Servers=New-Object System.Collections.ArrayList
$script:Client=$null
$script:ClientPidFile=$null
$script:Bridge=$null
$script:Stage='startup'
$script:Backend='sycl'
$script:LastGpu=[datetime]::MinValue
$script:LastEventCheck=[datetime]::MinValue
$script:Started=Get-Date
$script:Status='running'
$script:MonitorErrors=0
$script:Seq=0
$script:Completed=@{}
$mutex=New-Object System.Threading.Mutex($false,'Local\SpoolB60Run')
$locked=$false
$WinPython=(Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source)
if(-not $WinPython){throw 'Add Python 3.12 to PATH as python.exe.'}

function Start-Hidden([string]$exe,[string[]]$arguments,[string]$logBase,[string]$workDir=$Root) {
 $quoted=@(foreach($a in $arguments){
   if($a -match '[\s"]'){'"'+$a.Replace('"','\"')+'"'}else{$a}
 })
 $argline=$quoted -join ' '
 $p=Start-Process -FilePath $exe -ArgumentList $argline -WorkingDirectory $workDir -WindowStyle Hidden -PassThru -RedirectStandardOutput "$logBase.out.log" -RedirectStandardError "$logBase.err.log"
 $null=$p.Handle
 return $p
}
function Stop-Owned($p) {
 if($null -eq $p){return}
 try {
  if(-not $p.HasExited){
   $null=Start-Process -FilePath "$env:SystemRoot\System32\taskkill.exe" -ArgumentList "/PID $($p.Id) /T /F" -WindowStyle Hidden -PassThru -Wait
  }
 } catch {}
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
function Set-Stage([string]$s) {
 $script:Stage=$s
 Event 'stage' $s
 [IO.File]::WriteAllText("$Root\results\current.json",(@{run=$Run;stage=$s;status=$script:Status;pid=$PID;time=(Get-Date).ToString('o')}|ConvertTo-Json))
}
function Get-Conflicts {
 $conflicts=New-Object System.Collections.ArrayList
 $owned=@($PID)+@($script:Servers | ForEach-Object {$_.Process.Id})
 foreach($p in @(Get-CimInstance Win32_Process)) {
  if($owned -contains [int]$p.ProcessId){continue}
  $c=[string]$p.CommandLine
  $n=[string]$p.Name
  $bad=$false
  if($n -match '^(llama-server|llama-cli|llama-bench|llama-run|llama|ollama_llama|ollama-runner|sd-cli|stable-diffusion|whisper-server)\.exe$'){$bad=$true}
  if($n -match '^ollama.*\.exe$' -and $c -match '\b(run|runner)\b'){$bad=$true}
  if($n -match '^python') {
    if($c -match 'phaseattn|phase-attn|photonic|comfyui|spool_runner\.py|followup_runner\.py') {
      $bad=$true
    }
    elseif($c -match '(?i)(train|infer|benchmark|evaluate|eval|generate|torch|xpu|diffusers|transcri|embed).*\.py') {
      $bad=$true
    }
  }
  if($bad){[void]$conflicts.Add("$n PID $($p.ProcessId): $c")}
 }
 try {
   $samples=Get-Counter '\GPU Process Memory(*)\Dedicated Usage' -ErrorAction Stop
   $byPid=@{}
   foreach($s in $samples.CounterSamples){
     if($s.InstanceName -match '^pid_(\d+)_'){
       $id=[int]$Matches[1]
       if(-not $byPid.ContainsKey($id)){$byPid[$id]=0.0}
       if([double]$s.CookedValue -gt $byPid[$id]){$byPid[$id]=[double]$s.CookedValue}
     }
   }
   foreach($id in $byPid.Keys){
     if($owned -contains $id){continue}
     if($byPid[$id] -gt 1536MB){
       $p=Get-Process -Id $id -ErrorAction SilentlyContinue
       if($p -and $p.ProcessName -notin @('dwm','explorer','csrss','winlogon')){[void]$conflicts.Add(("GPU memory held by {0} PID {1}: {2:N2} GB" -f $p.ProcessName,$id,($byPid[$id]/1GB)))}
     }
   }
 } catch {
   throw "Unable to check other GPU memory use: $($_.Exception.Message)"
 }
 return @($conflicts.ToArray())
}
function Assert-NoConflict {
 $c=@(Get-Conflicts)
 if($c.Count -gt 0){throw ("CONFLICT: Spool refused to use the GPU because other work is running. "+($c -join ' ; '))}
}
function Get-GpuMemory {
 $c=Get-Counter '\GPU Adapter Memory(*)\Dedicated Usage','\GPU Adapter Memory(*)\Shared Usage' -ErrorAction Stop
 $ded=0.0;$shared=0.0
 foreach($s in $c.CounterSamples){
   if($s.Path -like '*Dedicated Usage'){$ded=[Math]::Max($ded,[double]$s.CookedValue)}
   elseif($s.Path -like '*Shared Usage'){$shared=[Math]::Max($shared,[double]$s.CookedValue)}
 }
 return @{dedicated=$ded/1GB;shared=$shared/1GB}
}
function Watch {
 $now=Get-Date
 if(($now-$script:LastGpu).TotalSeconds -ge 2){
   $script:LastGpu=$now
   try {
     $g=Get-GpuMemory
     $script:MonitorErrors=0
   } catch {
     $script:MonitorErrors++
     if($script:MonitorErrors -ge 5){throw "SAFETY ABORT: GPU memory monitoring failed repeatedly: $($_.Exception.Message)"}
     $g=$null
   }
   if($g){
     Write-JsonLine "$Run\gpu.jsonl" @{time=$now.ToString('o');stage=$script:Stage;dedicated_gb=[math]::Round($g.dedicated,4);shared_gb=[math]::Round($g.shared,4)}
     if($g.dedicated -gt 22){throw ("SAFETY ABORT: GPU dedicated memory reached {0:N2} GB, above 22 GB." -f $g.dedicated)}
   }
 }
 if(($now-$script:LastEventCheck).TotalSeconds -ge 8){
   $since=$script:LastEventCheck
   if($since -eq [datetime]::MinValue){$since=$script:Started}
   $script:LastEventCheck=$now
   $events=@()
   foreach($ln in 'System','Application'){
     try {
       $events+=@(Get-WinEvent -FilterHashtable @{LogName=$ln;StartTime=$since.AddSeconds(-2);Level=1,2,3} -ErrorAction Stop)
     } catch {
       if($_.FullyQualifiedErrorId -notmatch 'NoMatchingEventsFound'){
         Event 'monitor_warning' ("Could not read $ln event log: "+$_.Exception.Message)
       }
     }
   }
   foreach($e in $events){
     $prov=[string]$e.ProviderName
     $msg=[string]$e.Message
     if($prov -match '(?i)display|dxgkrnl|igfx|igdk|intel.*graphics|nvlddmkm|amdkmd|amdwddmg|LiveKernel' -or
        ($e.Id -eq 4101) -or
        ($prov -match 'Windows Error Reporting' -and $msg -match 'LiveKernelEvent') -or
        ($prov -match 'Intel' -and $msg -match '(?i)graphics|display|gpu|driver')) {
       throw ("SAFETY ABORT: display-driver event: $prov ID $($e.Id): "+($msg -replace '[\r\n]+',' '))
     }
   }
   $active=@($script:Servers | ForEach-Object {$_.Process.Id})
   foreach($p in @(Get-CimInstance Win32_Process | Where-Object {$_.Name -match '^(python.*|llama.*|ollama.*)\.exe$'})){
      if($active -contains [int]$p.ProcessId){continue}
          $c=[string]$p.CommandLine
      if($c -match 'phaseattn' -or $p.Name -match '^llama-(server|cli|bench)' -or ($p.Name -match '^ollama' -and $c -match '\brunner\b')){
         throw "CONFLICT: Another GPU process started during Spool: $($p.Name) PID $($p.ProcessId). Command: $c"
      }
   }
 }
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
   try {
     $r=Run-Short 'wsl.exe' @('-d','Ubuntu','--exec','bash',"$Linux/stop_step.sh",(To-Linux $script:ClientPidFile)) 15
     if($r.Code -ne 0){Event 'monitor_warning' ("WSL cleanup exit: "+$r.Code+" "+$r.Err)}
   } catch {Event 'monitor_warning' ("WSL cleanup: "+$_.Exception.Message)}
   $script:ClientPidFile=$null
 }
 Stop-Owned $script:Client
 $script:Client=$null
}
function Stop-Servers {
 foreach($s in @($script:Servers)){Stop-Owned $s.Process}
 $script:Servers.Clear()
 Start-Sleep -Seconds 2
}


$Models=@{
 '2B'=@{File="$Root\models\Qwen3.5-2B-Q4_K_M.gguf";Port=18400;Alias='Qwen/Qwen3.5-2B';Hash='aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223'};
 '9B'=@{File="$Root\models\Qwen3.5-9B-Q4_K_M.gguf";Port=18401;Alias='Qwen/Qwen3.5-9B';Hash='03b74727a860a56338e042c4420bb3f04b2fec5734175f4cb9fa853daf52b7e8'};
 '0.6B'=@{File="$Root\models\Qwen3-0.6B-Q4_K_M.gguf";Port=18402;Alias='Qwen/Qwen3-0.6B';Hash='ac2d97712095a558e31573f62f466a3f9d93990898b0ec79d7c974c1780d524a'}
}
function Start-Model([string]$name,[int]$slots,[int]$perSlot=2048) {
 Watch
 $m=$Models[$name]
 $exe="$Root\llama-b13774-$script:Backend\llama-server.exe"
 $dir=(Get-Item $exe).DirectoryName
 if(Get-NetTCPConnection -State Listen -LocalPort $m.Port -ErrorAction SilentlyContinue){throw "Port $($m.Port) is already in use."}
 $script:Seq++
 $base="$Run\$script:Backend\server-$($script:Seq)-$name-$slots"
 $a=@('-m',$m.File,'--host','127.0.0.1','--port',"$($m.Port)",'--alias',$m.Alias,'-ngl','99',
      '--parallel',"$slots",'--ctx-size',"$($slots*$perSlot)",'--no-kv-unified','--reasoning','off',
      '--cache-ram','256','--offline','--no-webui','--log-colors','off')
 if($script:SelectedDevice){$a+=@('--device',$script:SelectedDevice)}
 Write-JsonLine "$Run\commands.jsonl" @{time=(Get-Date).ToString('o');backend=$script:Backend;exe=$exe;args=$a}
 $p=Start-Hidden $exe $a $base $dir
 [void]$script:Servers.Add([pscustomobject]@{Process=$p;Name=$name;Port=$m.Port;Log=$base})
 $deadline=(Get-Date).AddSeconds(180)
 while((Get-Date) -lt $deadline){
   Watch
   if($p.HasExited){throw "SERVER: $($script:Backend) $name server exited with code $($p.ExitCode). See $base.err.log"}
   try {
      $health=Invoke-RestMethod -UseBasicParsing -Uri "http://127.0.0.1:$($m.Port)/health" -TimeoutSec 2
      if($health.status -eq 'ok'){
        $info=Invoke-RestMethod -UseBasicParsing -Uri "http://127.0.0.1:$($m.Port)/v1/models" -TimeoutSec 5
        if(@($info.data | ForEach-Object {$_.id}) -notcontains $m.Alias){throw "Model alias mismatch for $name"}
        $listeners=@(Get-NetTCPConnection -State Listen -LocalPort $m.Port -ErrorAction SilentlyContinue)
        foreach($l in $listeners){if($l.LocalAddress -notin @('127.0.0.1','::1')){throw "SAFETY ABORT: server on port $($m.Port) is not bound only to loopback."}}
        return
      }
   } catch {
      if($_.Exception.Message -match 'SAFETY ABORT|Model alias mismatch'){throw}
   }
   Start-Sleep -Milliseconds 1000
 }
 throw "SERVER: $($script:Backend) $name server did not become ready within 180 seconds."
}
function Invoke-Spool([string[]]$arguments,[string]$logBase,[int]$slots,[int]$timeout=7200) {
 $pf="$Run\client.pid"
 $script:Seq++
 $a=@('-d','Ubuntu','--exec','setsid','--wait','bash',"$Linux/run_step.sh",(To-Linux $pf),"$slots")+$arguments
 Write-JsonLine "$Run\commands.jsonl" @{time=(Get-Date).ToString('o');stage=$script:Stage;wsl_args=$a}
 $script:ClientPidFile=$pf
 $script:Client=Start-Hidden 'wsl.exe' $a $logBase
 $deadline=(Get-Date).AddSeconds($timeout)
 try {
  while(-not $script:Client.HasExited){
    Watch
    if((Get-Date) -gt $deadline){Event 'error' "Step timed out: $script:Stage";return 124}
    $dead=@($script:Servers | Where-Object {$_.Process.HasExited})
    if($dead.Count -gt 0){Event 'error' "Model server exited during $script:Stage";return 125}
    Start-Sleep -Milliseconds 700
  }
  $script:Client.WaitForExit()
  $code=$script:Client.ExitCode
  Remove-Item -LiteralPath $pf -Force -ErrorAction SilentlyContinue
  $script:ClientPidFile=$null
  $script:Client=$null
  Watch
  return $code
 } finally {
  if($script:Client){Stop-Client}
 }
}
function Ensure-Bridge {
 if($script:Bridge){return}
 New-Item -ItemType Directory -Force "$Run\network" | Out-Null
 $script:Bridge=Start-Hidden $WinPython @('-u',"$Root\bridge.py",'windows') "$Run\network\bridge"
 $deadline=(Get-Date).AddSeconds(30)
 while((Get-Date) -lt $deadline){
   if($script:Bridge.HasExited){throw "NETWORK: WSL loopback bridge exited. See $Run\network."}
   $ready=Run-Short 'wsl.exe' @('-d','Ubuntu','--exec',"$Linux/venv/bin/python",'-c','import socket; [socket.create_connection((chr(49)+chr(50)+chr(55)+chr(46)+chr(48)+chr(46)+chr(48)+chr(46)+chr(49),p),timeout=1).close() for p in (18410,18411,18412)]') 15
   if($ready.Code -eq 0){
      Event 'network' 'WSL connects to Windows through a local bridge; all listening ports and model servers use 127.0.0.1.'
      return
   }
   Start-Sleep -Milliseconds 500
 }
 throw 'NETWORK: WSL loopback bridge did not start.'
}
function Find-Device {
 Assert-NoConflict
 Watch
 $exe="$Root\llama-b13774-$script:Backend\llama-server.exe"
 $script:SelectedDevice=$null
 $r=Run-Short $exe @('--list-devices') 60
 $text=$r.Out+[Environment]::NewLine+$r.Err
 [IO.File]::WriteAllText("$Run\$script:Backend\devices.txt",$text)
 if($r.Code -ne 0){throw "SERVER: $($script:Backend) device listing failed: $text"}
 $devices=@()
 foreach($line in ($text -split '[\r\n]+')){
   if($line -match '^\s*([A-Za-z]+\d+)\s*:\s*(.+)$'){
     $devices+=[pscustomobject]@{Id=$Matches[1];Name=$Matches[2]}
   }
 }
 $b60=@($devices | Where-Object {$_.Name -match 'B60'})
 if($b60.Count -eq 0){throw "SERVER: $($script:Backend) did not list Intel Arc Pro B60. $text"}
 $script:SelectedDevice=$b60[0].Id
 $hw=@{actual_hardware='Intel Arc Pro B60 24 GB';backend=$script:Backend;device=$script:SelectedDevice;llama_cpp='b13774';spool_commit='7ca885a56ba408444b84cdc7463a742425912a55';benchmark_label='rtx-pro-6000';note='Required placeholder only. Not an RTX measurement.';openrouter=$false}
 [IO.File]::WriteAllText("$Run\$script:Backend\hardware.json",($hw|ConvertTo-Json))
}
function Clear-Ollama {
 $env:OLLAMA_HOST='127.0.0.1:11436'
 $listener=Get-NetTCPConnection -State Listen -LocalPort 11436 -ErrorAction SilentlyContinue
 if(-not $listener){Event 'ollama' 'B60 Ollama on port 11436 was not listening; no model needed unloading.';Remove-Item Env:OLLAMA_HOST -ErrorAction SilentlyContinue;return}
 $ollama=(Get-Command ollama.exe -ErrorAction SilentlyContinue).Source
 if(-not $ollama){$ollama="$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"}
 try {
   $r=Run-Short $ollama @('ps') 20
   if($r.Code -ne 0){throw "Ollama ps failed: $($r.Err)"}
   [IO.File]::WriteAllText("$Run\ollama-before.txt",$r.Out)
   $ps=Invoke-RestMethod -UseBasicParsing -Uri 'http://127.0.0.1:11436/api/ps' -TimeoutSec 10
   foreach($m in @($ps.models)){
     if($m -and $m.name){
       $u=Run-Short $ollama @('stop',[string]$m.name) 30
       if($u.Code -ne 0){throw "Could not unload Ollama model $($m.name): $($u.Err)"}
       Event 'ollama' "Unloaded Ollama model $($m.name); Ollama itself was left installed and running."
     }
   }
   Start-Sleep -Seconds 2
   $after=Invoke-RestMethod -UseBasicParsing -Uri 'http://127.0.0.1:11436/api/ps' -TimeoutSec 10
   if(@($after.models | Where-Object {$null -ne $_}).Count -gt 0){throw 'Ollama still has loaded models.'}
 } finally {Remove-Item Env:OLLAMA_HOST -ErrorAction SilentlyContinue}
}
function Read-JsonLines([string]$path) {
 if(Test-Path -LiteralPath $path){
  foreach($l in [IO.File]::ReadAllLines($path)){
   if($l.Trim()){try {$l|ConvertFrom-Json} catch {}}
  }
 }
}
function Get-Best([string]$model) {
 $best=0
 $dir="$Run\$script:Backend"
 $trials=@()
 foreach($kind in 'capacity','extended'){
  $d="$dir\$kind"
  if(Test-Path $d){
   foreach($f in @(Get-ChildItem -LiteralPath $d -Directory | Where-Object {$_.Name -like "$model-slots-*"})){
    foreach($file in @(Get-ChildItem -LiteralPath $f.FullName -Recurse -Filter trials.jsonl)){
      $group=@{}
      foreach($t in @(Read-JsonLines $file.FullName)){
       if($t.warmup){continue}
       $n=[string]$t.agents
       if(-not $group.ContainsKey($n)){$group[$n]=0}
       if($t.passed){$group[$n]++;if($group[$n] -ge 3 -and [int]$n -gt $best){$best=[int]$n}}
       else {$group[$n]=0}
      }
    }
   }
  }
 }
 return $best
}
function Get-BestSlots([string]$model) {
 $best=-1;$bestRate=-1.0;$chosen=4
 foreach($kind in 'capacity','extended'){
  $d="$Run\$script:Backend\$kind"
  if(Test-Path $d){
   foreach($f in @(Get-ChildItem -LiteralPath $d -Directory | Where-Object {$_.Name -like "$model-slots-*"})){
    $slots=[int]($f.Name -replace '^.*-slots-','')
    foreach($file in @(Get-ChildItem -LiteralPath $f.FullName -Recurse -Filter trials.jsonl)){
      foreach($t in @(Read-JsonLines $file.FullName)){
       if($t.passed -and -not $t.warmup){
        if([int]$t.agents -gt $best -or ([int]$t.agents -eq $best -and [double]$t.calls_s -gt $bestRate)){
          $best=[int]$t.agents;$bestRate=[double]$t.calls_s;$chosen=$slots
        }
       }
      }
    }
   }
  }
 }
 return $chosen
}


function Write-Summary([string]$status) {
 try {
   $pf="$Run\summary.pid"
   $r=Run-Short 'wsl.exe' @('-d','Ubuntu','--exec','bash',"$Linux/run_step.sh",(To-Linux $pf),'1','summary',$LRun,$status) 120
   if($r.Code -ne 0){Event 'summary_error' ($r.Out+$r.Err)}
 } catch {Event 'summary_error' $_.Exception.Message}
}
function Is-Fatal([string]$message) {
 return $message -match '^(SAFETY ABORT|CONFLICT|NETWORK):'
}
function Run-Protocol([string]$name) {
 $key="protocol-$name"
 if($script:Completed.ContainsKey($key)){return}
 for($attempt=1;$attempt -le 2;$attempt++){
   $b=$script:Backend
   $dir="$Run\$b\protocols"
   New-Item -ItemType Directory -Force $dir | Out-Null
   $slots=$ParallelSlots;$ctx=2048
   if($attempt -eq 2){$slots=[Math]::Max(1,[int][Math]::Floor($ParallelSlots/2));$ctx=4096}
   Set-Stage "$b/protocol/$name"
   Stop-Servers
   Start-Model '2B' $slots $ctx
   if($name -eq 'hierarchical'){
      Start-Model '9B' 1 $ctx
      Start-Model '0.6B' $slots $ctx
   }
   $log="$dir\$name-attempt-$attempt"
   $code=Invoke-Spool @('protocol',$name,'--out',"$LRun/$b/protocols/$name") $log $slots 3600
   if($code -eq 0){$script:Completed[$key]=$true;break}
   $text=''
   foreach($f in @("$log.out.log","$log.err.log")){if(Test-Path $f){$text+=[IO.File]::ReadAllText($f)}}
   if($attempt -eq 1 -and $text -match '(?i)context size|context length|exceeds.*(context|n_ctx)|context.*exceed|too many tokens|input is too large|exceed_context'){
      Move-Item -LiteralPath "$dir\$name" -Destination "$dir\$name-context-2048-failed"
      Event 'context_retry' "$name exceeded the initial context; retrying with 4096 tokens per slot."
      continue
   }
   Event 'error' "$name failed on $b with exit code $code."
   if($b -eq 'sycl'){throw "PROTOCOL: $name failed on SYCL; trying Vulkan."}
   break
 }
 Stop-Servers
 Write-Summary 'running'
}
function Move-Incomplete([string]$path) {
 if(Test-Path -LiteralPath $path){
   Move-Item -LiteralPath $path -Destination ($path+'-previous-attempt-'+(Get-Date -Format 'HHmmss'))
 }
}
function Run-All {
 $b=$script:Backend
 New-Item -ItemType Directory -Force "$Run\$b" | Out-Null
 Find-Device

 foreach($name in 'peer_to_peer','hierarchical','debate'){Run-Protocol $name}

 Stop-Servers
 if(-not $script:Completed.ContainsKey('dedicated')){
   Clear-Ollama
   Assert-NoConflict
   $g=Get-GpuMemory
   Event 'gpu_dedicated' ("Before capacity sweep: {0:N2} GB dedicated GPU memory in use." -f $g.dedicated)
   if($g.dedicated -gt 4){throw ("CONFLICT: {0:N2} GB of GPU memory is already in use before the capacity sweep." -f $g.dedicated)}
   $script:Completed['dedicated']=$true
 }

 # If an earlier backend completed some capacity work, preserve it and continue only missing stages.
 foreach($model in '0.6B','2B'){
   $m=$Models[$model]
   $failedSlots=$false
   foreach($slots in @(4,8,16,32,64,128)){
      $key="capacity-$model-$slots"
      if($script:Completed.ContainsKey($key)){continue}
      $k="$model-slots-$slots"
      Stop-Servers
      $isExtended=$slots -ge 64
      $kind=if($isExtended){'extended'}else{'capacity'}
      Set-Stage "$b/$kind/$k"
      $dir="$Run\$b\$kind\$k"
      Move-Incomplete $dir
      New-Item -ItemType Directory -Force $dir | Out-Null
      try {
         Start-Model $model $slots
      } catch {
         $msg=$_.Exception.Message
         Stop-Servers
         if($isExtended -and $msg -like 'SERVER:*' -and $b -ne ''){
            # On SYCL, a capacity-only startup failure may be a memory limit.
            # If this is the first extended server and no memory pressure was seen, allow fallback.
            Event 'capacity_stop' "$model at $slots slots could not start on $($b.ToUpper()): $msg"
            $script:Completed[$key]=$true
            $failedSlots=$true
            break
         }
         throw
      }
      New-Item -ItemType Directory -Force "$Run\$b" | Out-Null
      Copy-Item -LiteralPath "$Run\$b\hardware.json" -Destination "$dir\hardware.json" -Force

      if(-not $isExtended){
         $code=Invoke-Spool @('capacity','--','--hardware','rtx-pro-6000','--model',$model,'--endpoints',"http://127.0.0.1:$($m.Port+10)/v1",
            '--snapshot','bench/market.json','--start','24','--maximum','300','--step','24','--slots',"$slots",
            '--repeats','3','--deadline','360','--results',"$LRun/$b/capacity/$k") "$dir\benchmark" $slots 14400
         Event 'capacity_result' "$model slots=$slots exit=$code"
         if($code -ne 0 -and $b -eq 'sycl' -and (Get-Best $model) -eq 0){
            throw "PROTOCOL: $model capacity benchmark failed on SYCL before any passing cycle."
         }
      } else {
         # First establish that this larger slot count can run a small cycle, then increase population.
         $best=Get-Best $model
         $start=300
         if($best -ge 300){$start=600}
         elseif($best -gt 0){$start=[Math]::Min(300,$best+24)}
         else {$start=24}
         $code=Invoke-Spool @('extended','--out',"$LRun/$b/extended/$k",'--model',$model,'--endpoint',"http://127.0.0.1:$($m.Port+10)/v1",
              '--slots',"$slots",'--start',"$start",'--deadline','360','--refine') "$dir\benchmark" $slots 21600
         Event 'extended_stop' "$model extended test at $slots slots on $($b.ToUpper()) ended with exit code $code; highest passing size so far: $(Get-Best $model) agents."
      }
      $script:Completed[$key]=$true
      Stop-Servers
      Write-Summary 'running'
      if($isExtended){
         $sum=$null
         if(Test-Path "$dir\extended-summary.json"){$sum=Get-Content -Raw "$dir\extended-summary.json"|ConvertFrom-Json}
         if($slots -eq 128){break}
      }
   }
   if($failedSlots){
      foreach($s in @(64,128)){
        $key="capacity-$model-$s"
        if(-not $script:Completed.ContainsKey($key)){
           $script:Completed[$key]=$true
           Event 'capacity_stop' "$model at $s slots skipped after a server startup failure at a smaller extended slot count."
        }
      }
   }
 }
 Stop-Servers

 if(-not $script:Completed.ContainsKey('quality')){
   Set-Stage "$b/quality"
   $qslots=[Math]::Min(32,[int](Get-BestSlots '2B'))
   $qslots=[Math]::Max(4,$qslots)
   $dir="$Run\$b\quality"
   New-Item -ItemType Directory -Force $dir | Out-Null
   Start-Model '2B' $qslots
   $maxQ=64
   if((Get-Best '2B') -ge 128){$maxQ=128}
   if(-not $script:Completed.ContainsKey('other')){
      if(Test-Path "$Run\sycl\quality\trials.jsonl"){
        if($b -eq 'vulkan'){Copy-Item -LiteralPath "$Run\sycl\quality\trials.jsonl" -Destination "$dir\trials.jsonl" -Force}
      }
   }
   $code=Invoke-Spool @('quality','--out',"$LRun/$b/quality",'--questions',"$LRun/quality-questions.jsonl",'--slots',"$qslots",'--max-quality-agents',"$maxQ") "$dir\quality" $qslots 43200
   Stop-Servers
   if($code -ne 0){
      Event 'error' "Quality sweep on $b ended with exit code $code."
      if($b -eq 'sycl'){throw 'PROTOCOL: Quality sweep failed on SYCL; trying Vulkan.'}
   }
   $script:Completed['quality']=$true
   Write-Summary 'running'
 }

 if(-not $script:Completed.ContainsKey('mixed')){
   Set-Stage "$b/mixed"
   $dir="$Run\$b\mixed"
   New-Item -ItemType Directory -Force $dir | Out-Null
   $available='0.6B,2B,9B'
   $lead=4;$slots=8
   try {
      Start-Model '9B' $lead
      Start-Model '2B' $slots
      Start-Model '0.6B' $slots
   } catch {
      $msg=$_.Exception.Message
      Stop-Servers
      if($msg -notlike 'SERVER:*'){throw}
      Event 'error' "Three-model startup failed; retrying with fewer slots. $msg"
      $lead=1;$slots=4
      try {
         Start-Model '9B' $lead
         Start-Model '2B' $slots
         Start-Model '0.6B' $slots
      } catch {
         $msg=$_.Exception.Message
         Stop-Servers
         if($msg -notlike 'SERVER:*'){throw}
         Event 'error' "9B model could not run with the other models. $msg"
         Start-Model '2B' $slots
         Start-Model '0.6B' $slots
         $available='0.6B,2B'
      }
   }
   if($b -eq 'vulkan' -and (Test-Path "$Run\sycl\mixed\trials.jsonl")){
      foreach($f in 'trials.jsonl','selection.json'){
        if(Test-Path "$Run\sycl\mixed\$f"){Copy-Item -LiteralPath "$Run\sycl\mixed\$f" -Destination "$dir\$f" -Force}
      }
   }
   $qualityDir="$LRun/$b/quality"
   if(-not (Test-Path "$Run\$b\quality\trials.jsonl")){
      if(Test-Path "$Run\sycl\quality\trials.jsonl"){$qualityDir="$LRun/sycl/quality"}
   }
   $code=Invoke-Spool @('mixed','--out',"$LRun/$b/mixed",'--questions',"$LRun/quality-questions.jsonl",'--quality',$qualityDir,
       '--slots',"$slots",'--lead-slots',"$lead",'--available',$available) "$dir\mixed" $slots 43200
   if($code -ne 0){
      Event 'error' "Model-mixture experiment on $b ended with exit code $code."
      if($b -eq 'sycl'){throw 'PROTOCOL: Model-mixture experiment failed on SYCL; trying Vulkan.'}
   }
   $script:Completed['mixed']=$true
   Stop-Servers
 }
}
function Assert-Files {
 $files=@(
   @{Path="$Root\downloads\llama-b13774-bin-win-sycl-x64.zip";Hash='342d42b67331114551281bb38b956e718e455ecd176110123177c59b514ed662'},
   @{Path="$Root\downloads\llama-b13774-bin-win-vulkan-x64.zip";Hash='0c2e37166d739db7231e2c610e7450e7325f08d4c22a766fc36d9194f467776a'}
 )
 foreach($m in $Models.Values){$files+=@{Path=$m.File;Hash=$m.Hash}}
 foreach($f in $files){
   if(-not (Test-Path -LiteralPath $f.Path)){throw "Missing staged file: $($f.Path)"}
   $h=(Get-FileHash -Algorithm SHA256 -LiteralPath $f.Path).Hash
   if($h -ne $f.Hash){throw "Checksum mismatch: $($f.Path)"}
 }
}

$exitCode=0
try {
 try {$locked=$mutex.WaitOne(0)} catch [System.Threading.AbandonedMutexException] {$locked=$true}
 if(-not $locked){throw 'CONFLICT: Another Spool run is already active.'}
 Clear-Env
 New-Item -ItemType Directory -Force "$Root\results","$Root\tmp" | Out-Null
 if($CheckOnly){
   Assert-Files
   $c=@(Get-Conflicts)
   $report=@{files='verified';conflicts=$c;gpu=(Get-GpuMemory);time=(Get-Date).ToString('o')}
   [IO.File]::WriteAllText("$Root\staging\launch-check.json",($report|ConvertTo-Json -Depth 5))
   if($c.Count){exit 2}
   exit 0
 }
 $initial=@(Get-Conflicts)
 $other=@($initial | Where-Object {$_ -notmatch '^GPU memory held by ollama'})
 if($other.Count -gt 0){throw ("CONFLICT: Spool refused to use the GPU because other work is running. "+($other -join ' ; '))}
 New-Item -ItemType Directory -Force $Run | Out-Null
 Set-Stage 'preflight'
 Clear-Ollama
 Assert-NoConflict
 Assert-Files
 Copy-Item -LiteralPath "$Root\quality-questions.jsonl" -Destination "$Run\quality-questions.jsonl"
 foreach($port in 18400,18401,18402){
   if(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue){throw "Port $port is already in use on Windows."}
   $bind=Run-Short 'wsl.exe' @('-d','Ubuntu','--exec',"$Linux/venv/bin/python",'-c',"import socket;s=socket.socket();s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);s.bind(('127.0.0.1',$($port+10)));s.close()") 20
   if($bind.Code -ne 0){throw "NETWORK: Port $port is unavailable in WSL: $($bind.Err)"}
 }
 Ensure-Bridge
 Clear-Ollama
 foreach($backend in 'sycl','vulkan'){
   $script:Backend=$backend
   try {
      Run-All
      $errors=@(Read-JsonLines "$Run\events.jsonl" | Where-Object {$_.event -eq 'error'})
      if($errors.Count){$script:Status='completed with recorded errors'}else{$script:Status='completed'}
      break
   } catch {
      $msg=$_.Exception.Message
      if($script:Client){Stop-Client}
      Stop-Servers
      if(Is-Fatal $msg){throw}
      Event 'error' "$backend failed: $msg"
      if($backend -eq 'sycl'){
        Event 'fallback' "SYCL failed; switching to Vulkan. $msg"
        Write-Summary 'running'
        continue
      }
      $script:Status='failed'
      $exitCode=1
      break
   }
 }
} catch {
 $msg=$_.Exception.Message
 $exitCode=1
 if($msg -like 'SAFETY ABORT:*'){$script:Status='aborted';Event 'abort' $msg}
 elseif($msg -like 'CONFLICT:*'){$script:Status='blocked';Event 'abort' $msg}
 else {$script:Status='failed';Event 'error' $msg}
 if(-not (Test-Path $Run)){
   New-Item -ItemType Directory -Force "$Root\results" | Out-Null
   [IO.File]::WriteAllText("$Root\results\last-refusal.txt",("$(Get-Date -Format o) $msg"))
 }
} finally {
 try {if($script:Client){Stop-Client};Stop-Owned $null} catch {}
 try {if($script:Servers.Count){Stop-Servers}} catch {}
 try {if($script:Bridge){Stop-Owned $script:Bridge}} catch {}
 if(-not $CheckOnly -and (Test-Path $Run)){
   if($script:Status -eq 'running'){$script:Status='failed'}
   Write-Summary $script:Status
   [IO.File]::WriteAllText("$Root\results\current.json",(@{run=$Run;stage='finished';status=$script:Status;pid=$PID;exit_code=$exitCode;time=(Get-Date).ToString('o')}|ConvertTo-Json))
 }
 if($locked){$mutex.ReleaseMutex()}
 $mutex.Dispose()
}
exit $exitCode

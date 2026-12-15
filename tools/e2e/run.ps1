<#
.SYNOPSIS
  Score the end-to-end set: the one number the plan moves. Everything runs in Docker.

.DESCRIPTION
  1. builds jitmo-audit and the model worker from THIS checkout (cached after the first run),
  2. starts the structured Gemma on llama.cpp in a container,
  3. runs jitmo-audit over testset/e2e.txt (rules + MiniLM, then the app as it runs, with Gemma),
  4. scores the reports with tools/e2e/score.py and compares with tools/e2e/baselines/*.json.

  Nothing runs natively (Smart App Control blocks unsigned builds on the owner's PC).
  Needs the Docker images jitmo-rust and jitmo-train, and the sandbox folder with the models.

.EXAMPLE
  powershell -File tools\e2e\run.ps1                 # score the e2e set now
  powershell -File tools\e2e\run.ps1 -Check          # exit 1 on a new wrong action (the sprint gate)
  powershell -File tools\e2e\run.ps1 -Regression -Check   # also heldout, vision, audit_corpus, messy_typo
  powershell -File tools\e2e\run.ps1 -Record         # add a row to tools\e2e\history.csv
  powershell -File tools\e2e\run.ps1 -SaveBaseline   # write tools\e2e\baselines\*.json (lead only, see scoring.md)
  powershell -File tools\e2e\run.ps1 -Encoder minilm_tools_typo   # try another MiniLM folder
  powershell -File tools\e2e\run.ps1 -Memory         # one thread, sample the model container's memory
#>
param(
  [string]$Sandbox = $(if ($env:JITMO_SANDBOX) { $env:JITMO_SANDBOX } else { 'V:\Code\Jitmo-sandbox' }),
  [string]$Encoder = 'minilm_tools',                 # what the app ships today; folder under <Sandbox>\models
  [string]$Gemma = 'gemma-structured-Q4_K_M.gguf',   # file under <Sandbox>\models
  [string]$Label = '',
  [switch]$Check, [switch]$Record, [switch]$Regression, [switch]$SaveBaseline, [switch]$Memory, [switch]$NoBuild
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
if (-not $Label) { $Label = (git -C $repo rev-parse --short HEAD).Trim() }
$out = Join-Path $Sandbox "results\e2e\$stamp-$Label"
New-Item -ItemType Directory -Force $out | Out-Null
$rel = "/sandbox/results/e2e/$stamp-$Label"
$net = "e2e-net-$stamp"; $llm = "e2e-llm-$stamp"
$threads = if ($Memory) { 1 } else { 4 }
$env:MSYS_NO_PATHCONV = '1'
$failed = $false

function Run-Audit([string]$corpus, [string]$name, [bool]$withGemma) {
  $extra = if ($withGemma) { "--llm-runtime http://${llm}:8080 --llm-model /sandbox/models/$Gemma" } else { '' }
  $t = '/sandbox/linux-target-e2e/release'
  $cmd = "cd /repo && $t/jitmo-audit --worker $t/jitmo-model-worker --models /sandbox/models/$Encoder " +
         "--corpus testset/$corpus --threads $threads --md $rel/$name.md $extra > $rel/$name.log 2>&1"
  docker run --rm --network $net -v "${repo}:/repo:ro" -v "${Sandbox}:/sandbox" jitmo-rust sh -c $cmd | Out-Null
}
# Score one report. Returns the exit code of score.py (1 = a new wrong action or fewer right).
function Score([string]$corpus, [string]$name, [string]$baseline, [bool]$check) {
  $a = @('--corpus', "/repo/testset/$corpus", '--report', "$rel/$name.md", '--log', "$rel/$name.log",
         '--label', "$name $Label", '--md-out', "$rel/$name-score.md", '--json', "$rel/$name-score.json")
  if ($baseline -and (Test-Path (Join-Path $repo "tools\e2e\baselines\$baseline.json"))) {
    $a += @('--baseline', "/repo/tools/e2e/baselines/$baseline.json"); if ($check) { $a += '--check' }
  }
  if ($name -eq 'e2e-rules') { docker run --rm -v "${repo}:/repo:ro" -v "${Sandbox}:/sandbox" jitmo-train python3 -I /repo/tools/e2e/score.py @a | Out-Null }
  else { docker run --rm -v "${repo}:/repo:ro" -v "${Sandbox}:/sandbox" jitmo-train python3 -I /repo/tools/e2e/score.py @a | Out-Host }
  return [int]$LASTEXITCODE
}

if (-not $NoBuild) {
  Write-Host '== build (cached after the first run)'
  docker run --rm -v "${repo}:/repo:ro" -v "${Sandbox}:/sandbox" -v "${Sandbox}\linux-cargo\registry:/usr/local/cargo/registry" `
    -e CARGO_TARGET_DIR=/sandbox/linux-target-e2e -e CARGO_BUILD_JOBS=4 jitmo-rust `
    sh -c 'cd /repo && cargo build --release -p jitmo-testset-runner -p jitmo-model-worker 2>&1 | tail -3'
}

docker network create $net | Out-Null
try {
  docker run -d --rm --name $llm --network $net -v "${Sandbox}:/sandbox:ro" jitmo-train `
    /opt/llama.cpp/build/bin/llama-server -m /sandbox/models/$Gemma -c 2048 -t 3 --host 0.0.0.0 --port 8080 | Out-Null
  Start-Sleep 10

  Write-Host '== audit: rules + MiniLM only, then the app as it runs (with Gemma)'
  Run-Audit 'e2e.txt' 'e2e-rules' $false
  $job = $null
  if ($Memory) {  # sample the model container's memory while the Gemma run goes
    $job = Start-Job { param($n) $m = 0; 1..900 | ForEach-Object { $s = docker stats --no-stream --format '{{.MemUsage}}' $n 2>$null
      if ($s -match '([\d.]+)(MiB|GiB)') { $v = [double]$Matches[1]; if ($Matches[2] -eq 'GiB') { $v *= 1024 }; if ($v -gt $m) { $m = $v } }; Start-Sleep 2 }; $m } -ArgumentList $llm
  }
  Run-Audit 'e2e.txt' 'e2e-gemma' $true
  $sets = @(, @('e2e.txt', 'e2e-gemma', 'e2e'))
  if ($Regression) {
    foreach ($s in @('heldout', 'vision_corpus', 'audit_corpus', 'messy_typo')) {
      Run-Audit "$s.txt" "$s-gemma" $true
      $sets += , @("$s.txt", "$s-gemma", $s)
    }
  }
  if ($job) { Stop-Job $job; $peak = (Receive-Job $job | Select-Object -Last 1); Write-Host "model container peak memory (MiB): $peak" }

  Write-Host "`n== rules + MiniLM only (for comparison)"
  Score 'e2e.txt' 'e2e-rules' '' $false | Out-Null
  Get-Content "$out\e2e-rules-score.md" -TotalCount 5

  foreach ($s in $sets) {
    Write-Host "`n== $($s[2]): the app as it runs (rules + MiniLM + Gemma)"
    $code = Score $s[0] $s[1] $s[2] $Check.IsPresent
    if ($code -ne 0) { $failed = $true }
  }
  if ($SaveBaseline) {
    New-Item -ItemType Directory -Force (Join-Path $repo 'tools\e2e\baselines') | Out-Null
    foreach ($s in $sets) { Copy-Item "$out\$($s[1])-score.json" (Join-Path $repo "tools\e2e\baselines\$($s[2]).json") -Force }
    Write-Host 'baselines written to tools\e2e\baselines (commit them only in a story that says so)'
  }
  if ($Record) {
    $j = Get-Content "$out\e2e-gemma-score.json" -Raw | ConvertFrom-Json
    $row = '{0},{1},{2},{3},{4:N1},{5},{6},{7:N1}' -f (Get-Date -Format 'yyyy-MM-dd'), $Label, $j.summary.n, $j.summary.right, $j.summary.right_pct, $j.summary.wrong_ran, $j.summary.needless_q, $j.summary.needless_q_pct
    $hist = Join-Path $repo 'tools\e2e\history.csv'
    if (-not (Test-Path $hist)) { 'date,commit,requests,right,right_pct,wrong_ran,needless_q,needless_q_pct' | Set-Content $hist }
    Add-Content $hist $row
    Write-Host "recorded: $row"
  }
  Write-Host "`nfull results: $out"
  if ($Check -and $failed) { Write-Host 'CHECK FAILED'; exit 1 }
}
finally {
  docker stop $llm 2>$null | Out-Null
  docker network rm $net 2>$null | Out-Null
}

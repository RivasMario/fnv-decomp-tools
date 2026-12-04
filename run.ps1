# FNV decomp loop: Ghidra analyzes here, the home Ollama box names functions.
#   .\run.ps1 analyze   import + auto-analyze FalloutNV.exe, export unnamed functions
#   .\run.ps1 name      send exported functions to Ollama (resumable; Ctrl+C any time)
#   .\run.ps1 apply     write names.jsonl back into the Ghidra project, re-export the rest
param([Parameter(Mandatory)][ValidateSet('analyze', 'name', 'apply')]$Step,
      [string]$Model = 'qwen2.5-coder:14b')
$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
$exe = 'C:\Program Files (x86)\Steam\steamapps\common\Fallout New Vegas\FalloutNV.exe'
$proj = Join-Path $root 'ghidra'
$out = Join-Path $root 'out'
$env:JAVA_HOME = 'C:\Program Files\Eclipse Adoptium\jdk-21.0.13.10002-hotspot'
$headless = "$HOME\tools\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat"
New-Item -ItemType Directory -Force $proj, $out | Out-Null

switch ($Step) {
    'analyze' {
        & $headless $proj fnv -import $exe -overwrite -max-cpu 14 `
            -scriptPath "$root\ghidra_scripts" `
            -postScript ExportDecomp.java "$out\decomp.jsonl" unnamed `
            -log "$out\analyze.log"
    }
    'name' {
        python -I "$root\llm_rename.py" "$out\decomp.jsonl" "$out\names.jsonl" --model $Model
    }
    'apply' {
        & $headless $proj fnv -process FalloutNV.exe -noanalysis `
            -scriptPath "$root\ghidra_scripts" `
            -postScript ApplyNames.java "$out\names.jsonl" `
            -postScript ExportDecomp.java "$out\decomp.jsonl" unnamed `
            -log "$out\apply.log"
    }
}

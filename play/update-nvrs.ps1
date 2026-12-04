# Rebuild the local nv-rs play build: latest upstream main + our PR branches + local debug logging.
#   .\update-nvrs.ps1            (repo at ~/src/nv-rs; remotes: origin = slaterain/nv-rs, fork = RivasMario/nv-rs)
# A merge conflict stops before building, so the last good nv-viewer.exe stays in place.
$ErrorActionPreference = 'Stop'
$repo = "$HOME\src\nv-rs"
Push-Location $repo
try {
    git fetch -q origin
    git fetch -q fork
    git checkout -q -B local/play origin/main
    foreach ($b in 'fork/fix/rdp-absolute-mouse', 'fork/fix/resizable-window', 'fork/local/debug') {
        git merge -q --no-edit $b
        if ($LASTEXITCODE) { git merge --abort; throw "merge of $b conflicts: rebase that branch on main first" }
    }
    cargo build --locked --profile play-opt -p nv-viewer
    if ($LASTEXITCODE) { throw 'build failed' }
    cargo test --locked -p engine-platform --lib d3d9real
    "built: $(git log --oneline -1 origin/main)"
}
finally { Pop-Location }

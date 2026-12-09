param(
 [Parameter(Mandatory=$true)][string]$BlenderExe,
 [Parameter(Mandatory=$true)][string]$Source,
 [Parameter(Mandatory=$true)][string]$Reference,
 [Parameter(Mandatory=$true)][string]$Output
)
$ErrorActionPreference = "Stop"
$BlenderExe = (Resolve-Path -LiteralPath $BlenderExe).Path
$Source = (Resolve-Path -LiteralPath $Source).Path
$Reference = (Resolve-Path -LiteralPath $Reference).Path
$Output = [System.IO.Path]::GetFullPath($Output)
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $Source).Hash.ToLower() -ne "6b0cc3ed76f96f2104233ede6bd08a15b265b1ee56bae8b7e7414fe503aac090") {throw "Wrong source GLB; no silent fallback."}
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $Reference).Hash.ToLower() -ne "315fd3333339d620fa9a6946bfcef1747ee79747424adab7bb5b674ff5eeb26f") {throw "Wrong target image."}
if ((& $BlenderExe --version | Select-Object -First 1) -notmatch "Blender 4.5.3") {throw "Blender 4.5.3 required"}
New-Item -ItemType Directory -Force -Path $Output | Out-Null
function Invoke-Blender([string]$Script,[string[]]$ArgsForScript) {
    & $BlenderExe -b -t 4 --python-exit-code 1 --python $Script -- @ArgsForScript
    if ($LASTEXITCODE -ne 0) {throw "Native Blender stage failed: $Script"}
}
Invoke-Blender (Join-Path $PSScriptRoot "native_hair.py") @("production",$Source,(Join-Path $Output "native"))
Invoke-Blender (Join-Path $PSScriptRoot "portable_hair.py") @($Source,(Join-Path $Output "portable"))
$Candidate = Join-Path $Output "portable/portable_groom_NOT_FINAL.glb"
$Hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $Candidate).Hash.ToLower()
Invoke-Blender (Join-Path $PSScriptRoot "../v812/render.py") @($Candidate,(Join-Path $Output "portable_render"),$Hash)
Invoke-Blender (Join-Path $PSScriptRoot "face_native.py") @("prepare",$Source,(Join-Path $Output "face_baseline"))
Write-Host "Native diagnostic outputs only. Face marks and dynamic validation still required. Source has not been modified or uploaded."

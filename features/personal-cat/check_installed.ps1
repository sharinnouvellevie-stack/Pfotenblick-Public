param([Parameter(Mandatory=$true)][string]$InstallDir)
$ErrorActionPreference='Stop'
$metadata=Get-Content -Raw -LiteralPath (Join-Path $InstallDir 'pfotenblick-cat/personal-cat.json') | ConvertFrom-Json
if ($metadata.resource_id -ne 60123 -or $metadata.frames -ne 161 -or $metadata.rest_seconds -ne 120 -or $metadata.runtime_ai -or !$metadata.non_resource_sections_unchanged) { throw 'Unexpected personal cat metadata' }
if (-not ('PfotenblickPersonalCat.Resources' -as [type])) {
    # NSIS extracts a native System.dll plugin into its working directory.
    # CodeDom's implicit System.dll reference must resolve in the CLR folder.
    $previousCurrentDirectory=[Environment]::CurrentDirectory
    $runtimeDirectory=[Runtime.InteropServices.RuntimeEnvironment]::GetRuntimeDirectory()
    Push-Location -LiteralPath $runtimeDirectory
    try {
    [Environment]::CurrentDirectory=$runtimeDirectory
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace PfotenblickPersonalCat {
 public static class Resources {
  [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] public static extern IntPtr LoadLibraryEx(string file,IntPtr ignored,uint flags);
  [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] public static extern IntPtr FindResource(IntPtr module,IntPtr name,IntPtr type);
  [DllImport("kernel32.dll",SetLastError=true)] public static extern uint SizeofResource(IntPtr module,IntPtr resource);
  [DllImport("kernel32.dll",SetLastError=true)] public static extern IntPtr LoadResource(IntPtr module,IntPtr resource);
  [DllImport("kernel32.dll")] public static extern IntPtr LockResource(IntPtr resource);
  [DllImport("kernel32.dll")] public static extern bool FreeLibrary(IntPtr module);
 }
}
'@
    } finally {
        Pop-Location
        [Environment]::CurrentDirectory=$previousCurrentDirectory
    }
}
$viewer=Join-Path $InstallDir 'FirestormOS-Pfotenblick.exe'
$module=[PfotenblickPersonalCat.Resources]::LoadLibraryEx($viewer,[IntPtr]::Zero,0x22)
if ($module -eq [IntPtr]::Zero) { throw 'Viewer resources could not be opened as data' }
try {
    $resource=[PfotenblickPersonalCat.Resources]::FindResource($module,[IntPtr]60123,[IntPtr]10)
    if ($resource -eq [IntPtr]::Zero) { throw 'Personal cat resource missing' }
    $size=[PfotenblickPersonalCat.Resources]::SizeofResource($module,$resource)
    if ($size -le 8 -or $size -gt 16777216) { throw 'Invalid personal cat resource size' }
    $memory=[PfotenblickPersonalCat.Resources]::LockResource([PfotenblickPersonalCat.Resources]::LoadResource($module,$resource))
    if ($memory -eq [IntPtr]::Zero) { throw 'Personal cat resource unreadable' }
    $bytes=New-Object byte[] $size
    [Runtime.InteropServices.Marshal]::Copy($memory,$bytes,0,[int]$size)
    $algorithm=[Security.Cryptography.SHA256]::Create()
    try { $hash=[BitConverter]::ToString($algorithm.ComputeHash($bytes)).Replace('-','').ToLowerInvariant() }
    finally { $algorithm.Dispose() }
    if ($hash -ne $metadata.atlas_sha256) { throw 'Installed personal cat resource fingerprint differs' }
} finally { [void][PfotenblickPersonalCat.Resources]::FreeLibrary($module) }
Write-Output 'Persoenliche Titelleistenkatze: eingebettete Bewegungsbilder geprueft.'

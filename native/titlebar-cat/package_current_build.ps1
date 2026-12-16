$ErrorActionPreference = 'Stop'
python native/titlebar-cat/complete_package.py firestorm --current-build --base-run $env:GITHUB_RUN_ID --source-head $env:GITHUB_SHA --seven-zip 'C:\Program Files\7-Zip\7z.exe' --output build/complete --firestorm firestorm
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python features/writing-assist/check_writing.py build/complete/payload
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File features/writing-assist/profile_test.ps1 -InstallDir (Resolve-Path build/complete/payload).Path
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python features/homes/check_homes.py build/complete/payload
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python features/chatgpt-chat/prepare_chat.py build/complete/payload
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python features/inventory/check_inventory.py build/complete/payload
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python features/smooth-mode/prepare_smooth.py build/complete/payload
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python features/chatgpt-chat/prepare_session.py build/complete/payload
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python features/ai-inventory/prepare_local.py build/complete/payload
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -c "import sys; from pathlib import Path; sys.path.insert(0,'features/ai-inventory'); from apply_ai import check; print(check(Path('build/complete/payload')))"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& 'C:\Program Files (x86)\NSIS\makensis.exe' /V3 build/complete/probe_setup.nsi
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$probe = Start-Process -FilePath (Resolve-Path build/complete/Pfotenblick-Installationspruefung-Probe.exe).Path -Wait -PassThru
if ($probe.ExitCode -ne 0) { throw "Installer-context preflight failed: $($probe.ExitCode)" }
& 'C:\Program Files (x86)\NSIS\makensis.exe' /V3 build/complete/complete_setup.nsi
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

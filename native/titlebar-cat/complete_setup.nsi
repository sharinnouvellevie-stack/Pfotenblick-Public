; Injected into the pinned upstream viewer installer's install section.
; All viewer files, registry entries, standard shortcuts and the uninstaller
; are handled by that installer. No child installer or runtime helper is used.
@WRITING_INIT@
SetOutPath "$INSTDIR"
CreateShortCut "$INSTDIR\Pfotenblick.lnk" "$INSTDIR\$VIEWER_EXE" '@LAUNCH_ARGS@'@SHORTCUT_ICON_ARGS@
CreateShortCut "$DESKTOP\Pfotenblick.lnk" "$INSTDIR\$VIEWER_EXE" '@LAUNCH_ARGS@'@SHORTCUT_ICON_ARGS@
InitPluginsDir
SetOutPath "$PLUGINSDIR"
File "@PACKAGE_ROOT@\verify_complete.ps1"
@SHORTCUT_REPAIR@
DetailPrint "Installierte Katze, Pfötchen und Startverknüpfung prüfen..."
nsExec::ExecToStack /TIMEOUT=120000 '$\"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe$\" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $\"$PLUGINSDIR\verify_complete.ps1$\" -InstallDir $\"$INSTDIR$\"'
Pop $0
Pop $1
FileOpen $2 "$INSTDIR\Pfotenblick-Installationspruefung.txt" w
FileWrite $2 "$1$\r$\n"
FileClose $2
DetailPrint "$1"
${If} $0 != 0
  SetErrorLevel 1
  MessageBox MB_ICONSTOP "Die Abschlussprüfung ist fehlgeschlagen. Die Installation wurde nicht als erfolgreich markiert." /SD IDOK
  Abort
${EndIf}
SetOutPath "$INSTDIR"
SetErrorLevel 0

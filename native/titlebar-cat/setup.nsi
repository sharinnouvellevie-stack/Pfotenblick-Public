Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"

!ifndef APP_BINARY
  !define APP_BINARY "..\..\build\titlebar-cat\Release\PfotenblickKatze.exe"
!endif
!ifndef OUT_FILE
  !define OUT_FILE "Pfotenblick-Katze-1.0.1-Setup.exe"
!endif

Name "Pfotenblick – Katze in der Titelleiste 1.0.1"
OutFile "${OUT_FILE}"
InstallDir "$PROGRAMFILES64\Firestorm-Pfotenblick"
RequestExecutionLevel admin
Icon "assets\neko.ico"
SetCompressor /SOLID lzma
ShowInstDetails show

!define MUI_ABORTWARNING
!define MUI_DIRECTORYPAGE_TEXT_TOP "Wähle den Ordner deines Pfotenblick-Viewers. Schließe Pfotenblick vor dem Update."
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE CheckViewer
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TEXT "Die Katze ist bereit.$\r$\n$\r$\nStarte den Viewer über das neue Symbol Pfotenblick mit Katze auf deinem Desktop.$\r$\n$\r$\nSie läuft zur Mitte, legt sich zwei Minuten hin und läuft anschließend weiter."
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "German"

!macro FindViewer ROOT NAME
  ReadRegStr $0 ${ROOT} "SOFTWARE\The Phoenix Firestorm Project\${NAME}" ""
  ${If} ${FileExists} "$0\Firestorm-Pfotenblick.exe"
  ${OrIf} ${FileExists} "$0\FirestormOS-Pfotenblick.exe"
    StrCpy $INSTDIR $0
    Return
  ${EndIf}
!macroend

Function .onInit
  SetShellVarContext all
  SetRegView 64
  !insertmacro FindViewer HKCU "Firestorm-Pfotenblick"
  !insertmacro FindViewer HKLM "Firestorm-Pfotenblick"
  !insertmacro FindViewer HKCU "FirestormOS-Pfotenblick"
  !insertmacro FindViewer HKLM "FirestormOS-Pfotenblick"
  SetRegView 32
  !insertmacro FindViewer HKCU "Firestorm-Pfotenblick"
  !insertmacro FindViewer HKLM "Firestorm-Pfotenblick"
  !insertmacro FindViewer HKCU "FirestormOS-Pfotenblick"
  !insertmacro FindViewer HKLM "FirestormOS-Pfotenblick"
FunctionEnd

Function CheckViewer
  ${IfNot} ${FileExists} "$INSTDIR\Firestorm-Pfotenblick.exe"
  ${AndIfNot} ${FileExists} "$INSTDIR\FirestormOS-Pfotenblick.exe"
    MessageBox MB_ICONEXCLAMATION "Bitte wähle den Installationsordner von Pfotenblick. Dort muss Firestorm-Pfotenblick.exe oder FirestormOS-Pfotenblick.exe liegen."
    Abort
  ${EndIf}
  FindWindow $0 "PfotenblickTitlebarCatOverlay"
  ${If} $0 != 0
    MessageBox MB_ICONEXCLAMATION "Bitte schließe Pfotenblick mit Katze vor dem Update."
    Abort
  ${EndIf}
FunctionEnd

Section "Katze installieren"
  SetShellVarContext all
  Call CheckViewer
  SetRegView 64
  SetOutPath $INSTDIR
  ClearErrors
  File "${APP_BINARY}"
  ${If} ${Errors}
    MessageBox MB_ICONSTOP "Das Katzen-Update konnte nicht installiert werden. Bitte prüfe, ob Pfotenblick geschlossen ist und der Ordner beschreibbar ist."
    Abort
  ${EndIf}
  CreateShortcut "$DESKTOP\Pfotenblick mit Katze.lnk" "$INSTDIR\PfotenblickKatze.exe" "" "$INSTDIR\PfotenblickKatze.exe" 0
  CreateDirectory "$SMPROGRAMS\Pfotenblick"
  CreateShortcut "$SMPROGRAMS\Pfotenblick\Pfotenblick mit Katze.lnk" "$INSTDIR\PfotenblickKatze.exe" "" "$INSTDIR\PfotenblickKatze.exe" 0
  WriteUninstaller "$INSTDIR\PfotenblickKatze-Entfernen.exe"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\PfotenblickTitlebarCat" "DisplayName" "Pfotenblick – Katze in der Titelleiste"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\PfotenblickTitlebarCat" "DisplayVersion" "1.0.1"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\PfotenblickTitlebarCat" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\PfotenblickTitlebarCat" "UninstallString" '$\"$INSTDIR\PfotenblickKatze-Entfernen.exe$\"'
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\PfotenblickTitlebarCat" "DisplayIcon" "$INSTDIR\PfotenblickKatze.exe"
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\PfotenblickTitlebarCat" "NoModify" 1
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\PfotenblickTitlebarCat" "NoRepair" 1
SectionEnd

Section "Uninstall"
  SetRegView 64
  SetShellVarContext all
  FindWindow $0 "PfotenblickTitlebarCatOverlay"
  ${If} $0 != 0
    MessageBox MB_ICONEXCLAMATION "Bitte schließe Pfotenblick mit Katze vor dem Entfernen."
    Abort
  ${EndIf}
  Delete "$DESKTOP\Pfotenblick mit Katze.lnk"
  Delete "$SMPROGRAMS\Pfotenblick\Pfotenblick mit Katze.lnk"
  RMDir "$SMPROGRAMS\Pfotenblick"
  Delete "$INSTDIR\PfotenblickKatze.exe"
  Delete "$INSTDIR\PfotenblickKatze-Entfernen.exe"
  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\PfotenblickTitlebarCat"
SectionEnd

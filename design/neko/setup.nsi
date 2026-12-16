Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"

Name "Pfotenblick Neko – Design-Update"
OutFile "Pfotenblick-Neko-Design-Setup.exe"
InstallDir "$PROGRAMFILES64\Firestorm-Pfotenblick"
RequestExecutionLevel admin
Icon "neko.ico"
SetCompressor /SOLID lzma
ShowInstDetails show

!define MUI_ABORTWARNING
!define MUI_DIRECTORYPAGE_TEXT_TOP "Wähle den Installationsordner von Pfotenblick. Schließe den Viewer vor dem Update."
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE CheckViewer
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TEXT "Das Neko-Design wurde aktualisiert.$\r$\n$\r$\nStarte Pfotenblick und wähle unter Einstellungen → Oberflächendesign das Farbschema Pfotenblick Neko."
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_LANGUAGE "German"

!macro FindViewer ROOT NAME
  ReadRegStr $0 ${ROOT} "SOFTWARE\The Phoenix Firestorm Project\${NAME}" ""
  ${If} ${FileExists} "$0\skins\firestorm\themes\pfotenblick_neko\colors.xml"
    StrCpy $INSTDIR $0
    Return
  ${EndIf}
!macroend

Function .onInit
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
  ${IfNot} ${FileExists} "$INSTDIR\skins\firestorm\themes\pfotenblick_neko\colors.xml"
    MessageBox MB_ICONEXCLAMATION "Wähle den Ordner deiner installierten Pfotenblick-Version mit dem Neko-Farbschema."
    Abort
  ${EndIf}
  ${IfNot} ${FileExists} "$INSTDIR\Firestorm-Pfotenblick.exe"
  ${AndIfNot} ${FileExists} "$INSTDIR\FirestormOS-Pfotenblick.exe"
    MessageBox MB_ICONEXCLAMATION "In diesem Ordner wurde Pfotenblick nicht gefunden."
    Abort
  ${EndIf}
FunctionEnd

Section "Neko-Design aktualisieren"
  Call CheckViewer
  StrCpy $1 "$INSTDIR\skins\firestorm\themes\pfotenblick_neko"
  StrCpy $2 "$INSTDIR\skins\firestorm\themes\pfotenblick_neko.previous"
  ClearErrors
  CreateDirectory $2
  CopyFiles /SILENT "$1\*.*" $2
  ${If} ${Errors}
    MessageBox MB_ICONSTOP "Die Sicherung des vorhandenen Designs ist fehlgeschlagen. Bitte prüfe die Schreibrechte für diesen Ordner."
    Abort
  ${EndIf}
  SetOutPath $1
  ClearErrors
  File /r "pfotenblick_neko\*.*"
  ${If} ${Errors}
    ClearErrors
    CopyFiles /SILENT "$2\*.*" $1
    ${If} ${Errors}
      MessageBox MB_ICONSTOP "Das Update ist fehlgeschlagen. Die Sicherung liegt unter $2."
    ${Else}
      MessageBox MB_ICONSTOP "Das Update ist fehlgeschlagen. Das vorherige Design wurde wiederhergestellt."
    ${EndIf}
    Abort
  ${EndIf}
SectionEnd

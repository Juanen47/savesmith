; Savesmith's Windows installer (Inno Setup 6). Built by packaging\build.ps1, which passes AppVersion, BuildDir and OutDir.
; Installs per user in %LOCALAPPDATA%\Programs\Savesmith: no administrator rights needed. Saves, pairings and tables live in
; Documents\Savesmith and are kept on uninstall.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef BuildDir
  #define BuildDir "..\build\Savesmith"
#endif
#ifndef OutDir
  #define OutDir "..\dist"
#endif

[Setup]
AppId={{6C0F3E5A-2B7D-4E8A-9F31-4A6D0B9E7C21}
AppName=Savesmith
AppVersion={#AppVersion}
AppVerName=Savesmith {#AppVersion}
AppPublisher=Juan Enrique López Monteagudo
AppComments=Save editor for PS5 games
DefaultDirName={localappdata}\Programs\Savesmith
DefaultGroupName=Savesmith
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile={#BuildDir}\LICENSE
SetupIconFile=savesmith.ico
UninstallDisplayIcon={app}\savesmith.ico
OutputDir={#OutDir}
OutputBaseFilename=Savesmith-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
en.Launch=Start Savesmith
es.Launch=Abrir Savesmith
en.Desktop=Create a desktop shortcut
es.Desktop=Crear un acceso directo en el escritorio
en.Comment=Save editor for PS5 games
es.Comment=Editor de partidas de juegos de PS5

[Tasks]
Name: "desktopicon"; Description: "{cm:Desktop}"; Flags: unchecked

[Files]
Source: "{#BuildDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; a new version replaces the old code entirely (Documents\Savesmith is untouched)
Type: filesandordirs; Name: "{app}\core"
Type: filesandordirs; Name: "{app}\games"
Type: filesandordirs; Name: "{app}\vendor"
Type: filesandordirs; Name: "{app}\python"
; left by 0.1.0, when Savesmith was called Forja
Type: files; Name: "{app}\forja.pyw"
Type: files; Name: "{app}\forja.ico"
Type: files; Name: "{group}\Forja.lnk"
Type: files; Name: "{autodesktop}\Forja.lnk"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Icons]
Name: "{group}\Savesmith"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\savesmith.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\savesmith.ico"; Comment: "{cm:Comment}"
Name: "{autodesktop}\Savesmith"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\savesmith.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\savesmith.ico"; Comment: "{cm:Comment}"; Tasks: desktopicon

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\savesmith.pyw"""; WorkingDir: "{app}"; Description: "{cm:Launch}"; Flags: postinstall nowait skipifsilent

[UninstallRun]
; stop a running Savesmith (its python.exe / pythonw.exe from this folder) before removing it
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -Command ""Get-Process python,pythonw -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -like '{app}\python\*' } | Stop-Process -Force"""; Flags: runhidden; RunOnceId: "StopSavesmith"

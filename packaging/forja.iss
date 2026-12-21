; Forja's Windows installer (Inno Setup 6). Built by packaging\build.ps1, which passes AppVersion, BuildDir and OutDir.
; Installs per user in %LOCALAPPDATA%\Programs\Forja: no administrator rights needed. Saves, pairings and tables live in
; Documents\Forja and are kept on uninstall.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef BuildDir
  #define BuildDir "..\build\Forja"
#endif
#ifndef OutDir
  #define OutDir "..\dist"
#endif

[Setup]
AppId={{6C0F3E5A-2B7D-4E8A-9F31-4A6D0B9E7C21}
AppName=Forja
AppVersion={#AppVersion}
AppVerName=Forja {#AppVersion}
AppPublisher=Juan Enrique López Monteagudo
AppComments=Save editor for PS5 games
DefaultDirName={localappdata}\Programs\Forja
DefaultGroupName=Forja
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile={#BuildDir}\LICENSE
SetupIconFile=forja.ico
UninstallDisplayIcon={app}\forja.ico
OutputDir={#OutDir}
OutputBaseFilename=Forja-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
en.Launch=Start Forja
es.Launch=Abrir Forja
en.Desktop=Create a desktop shortcut
es.Desktop=Crear un acceso directo en el escritorio
en.Comment=Save editor for PS5 games
es.Comment=Editor de partidas de juegos de PS5

[Tasks]
Name: "desktopicon"; Description: "{cm:Desktop}"; Flags: unchecked

[Files]
Source: "{#BuildDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; a new version replaces the old code entirely (Documents\Forja is untouched)
Type: filesandordirs; Name: "{app}\core"
Type: filesandordirs; Name: "{app}\games"
Type: filesandordirs; Name: "{app}\vendor"
Type: filesandordirs; Name: "{app}\python"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Icons]
Name: "{group}\Forja"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\forja.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\forja.ico"; Comment: "{cm:Comment}"
Name: "{autodesktop}\Forja"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\forja.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\forja.ico"; Comment: "{cm:Comment}"; Tasks: desktopicon

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\forja.pyw"""; WorkingDir: "{app}"; Description: "{cm:Launch}"; Flags: postinstall nowait skipifsilent

[UninstallRun]
; stop a running Forja (its python.exe / pythonw.exe from this folder) before removing it
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -Command ""Get-Process python,pythonw -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -like '{app}\python\*' } | Stop-Process -Force"""; Flags: runhidden; RunOnceId: "StopForja"

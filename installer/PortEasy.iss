#define AppName "PortEasy"
#define AppVersion "1.0.0"
#define AppPublisher "PortEasy"

[Setup]
AppId={{A7869C6E-4CA0-4DF7-95B8-FD1C1813A349}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\PortEasy
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64
OutputDir=..\build\release
OutputBaseFilename=PortEasySetup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
Uninstallable=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a PortEasy desktop icon"; GroupDescription: "Shortcuts:"

[Dirs]
Name: "{app}\logs"
Name: "{app}\backups"
Name: "{app}\downloads"

[Files]
Source: "..\build\PortEasy\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
;Source: "..\build\playwright-browsers\*"; DestDir: "{app}\playwright-browsers"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\build\client-data\sources.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\build\client-data\config.json"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\build\client-data\scheduler\last_run.json"; DestDir: "{app}\scheduler"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\build\client-data\excel\Master_Port_Data.xlsx"; DestDir: "{app}\excel"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\build\client-data\pdfs\*"; DestDir: "{app}\pdfs"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "..\register_windows_task.ps1"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\PortEasy"; Filename: "{app}\PortEasy.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\PortEasy"; Filename: "{app}\PortEasy.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\register_windows_task.ps1"""; Flags: runhidden postinstall runasoriginaluser; StatusMsg: "Setting up automatic schedule..."

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\register_windows_task.ps1"" -Uninstall"; Flags: runhidden

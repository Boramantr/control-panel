; Control Panel — Inno Setup installer script
#define MyAppName       "Control Panel"
#define MyAppVersion    "1.0.0"
#define MyAppPublisher  "Boramantr"
#define MyAppURL        "https://github.com/Boramantr/control-panel"
#define MyAppExeName    "ControlPanel.exe"

[Setup]
AppId={{B0F7A3D4-8C8E-4D6E-9E5A-CONTROLPANEL01}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=installer_output
OutputBaseFilename=ControlPanel-Setup-{#MyAppVersion}
Compression=lzma2/ultra
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
LicenseFile=
SetupIconFile=

[Languages]
Name: "english";  MessagesFile: "compiler:Default.isl"
Name: "turkish";  MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "desktopicon";   Description: "{cm:CreateDesktopIcon}";  GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startupicon";   Description: "Start with Windows";       GroupDescription: "Startup:"; Flags: unchecked

[Files]
Source: "ControlPanel.exe";                       DestDir: "{app}"; Flags: ignoreversion
Source: "lib\LibreHardwareMonitorLib.dll";        DestDir: "{app}\lib"; Flags: ignoreversion skipifsourcedoesntexist
Source: "README.md";                              DestDir: "{app}"; Flags: ignoreversion isreadme

[Icons]
Name: "{group}\{#MyAppName}";              Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}";    Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}";        Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{userstartup}\{#MyAppName}";        Filename: "{app}\{#MyAppExeName}"; Tasks: startupicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent runascurrentuser

[UninstallDelete]
Type: files; Name: "{app}\history.db"

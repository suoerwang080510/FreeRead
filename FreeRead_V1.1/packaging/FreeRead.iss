[Setup]
AppId=FreeRead.LocalTranslator
AppName=FreeRead
AppVersion=1.1.1
DefaultDirName={localappdata}\Programs\FreeRead
DefaultGroupName=FreeRead
UninstallDisplayIcon={app}\FreeRead.exe
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\release
OutputBaseFilename=FreeRead_Setup_1.1.1
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
[Files]
Source: "..\dist\FreeRead\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
[Icons]
Name: "{group}\FreeRead"; Filename: "{app}\FreeRead.exe"
Name: "{autodesktop}\FreeRead"; Filename: "{app}\FreeRead.exe"; Tasks: desktopicon
Name: "{group}\Browser extension folder"; Filename: "{app}\extension"
[Run]
Filename: "{app}\FreeRead.exe"; Description: "Start FreeRead"; Flags: nowait postinstall skipifsilent

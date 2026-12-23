[Setup]
AppId=FreeRead.LocalTranslator
AppName=FreeRead
AppVersion=1.2.1
AppPublisher=FreeRead
DefaultDirName={localappdata}\Programs\FreeRead
DefaultGroupName=FreeRead
UninstallDisplayIcon={app}\FreeRead.exe
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\release
OutputBaseFilename=FreeRead_Setup_V1.2
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes

[Files]
Source: "..\dist\FreeRead\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: checkedonce

[Icons]
Name: "{group}\FreeRead"; Filename: "{app}\FreeRead.exe"
Name: "{autodesktop}\FreeRead"; Filename: "{app}\FreeRead.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\FreeRead.exe"; Description: "Launch FreeRead"; Flags: nowait postinstall skipifsilent

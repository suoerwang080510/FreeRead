[Setup]
AppId=FreeRead.LocalTranslator.V122
AppName=FreeRead V1.2.2
AppVersion=1.2.2
AppPublisher=FreeRead
DefaultDirName={localappdata}\Programs\FreeRead V1.2.2
DefaultGroupName=FreeRead V1.2.2
UninstallDisplayIcon={app}\FreeRead.exe
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\release
OutputBaseFilename=FreeRead_Setup_V1.2.2
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes

[Files]
Source: "..\dist\FreeRead\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: checkedonce

[Icons]
Name: "{group}\FreeRead V1.2.2"; Filename: "{app}\FreeRead.exe"
Name: "{autodesktop}\FreeRead V1.2.2"; Filename: "{app}\FreeRead.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\FreeRead.exe"; Description: "Launch FreeRead"; Flags: nowait postinstall skipifsilent

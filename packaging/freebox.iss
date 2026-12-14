#ifndef FreeBoxVersion
  #error "Supply the FreeBox version with /DFreeBoxVersion"
#endif

[Setup]
AppId={{213F2996-DA25-4A99-8C04-8ADF075E0D74}
AppName=FreeBox
AppVersion={#FreeBoxVersion}
VersionInfoVersion={#FreeBoxVersion}
LicenseFile=..\MICROSOFT-RUNTIME.txt
AppPublisher=FreeBox contributors
AppPublisherURL=https://github.com/MaxEnergy666/FreeBox
AppSupportURL=https://github.com/MaxEnergy666/FreeBox/issues
DefaultDirName={localappdata}\Programs\FreeBox
DefaultGroupName=FreeBox
PrivilegesRequired=lowest
MinVersion=10.0.17763
SetupArchitecture=x64
ArchitecturesAllowed=x64compatible and not arm64
ArchitecturesInstallIn64BitMode=x64compatible and not arm64
WizardStyle=modern
OutputDir=..\dist
OutputBaseFilename=FreeBox-Setup-x64
SetupIconFile=freebox.ico
UninstallDisplayIcon={app}\FreeBox.exe
CloseApplications=yes
CloseApplicationsFilter=FreeBox.exe
RestartApplications=no
Compression=lzma2/fast
SolidCompression=yes

[Languages]
Name: "chinese"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\FreeBox\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\FreeBox"; Filename: "{app}\FreeBox.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\FreeBox"; Filename: "{app}\FreeBox.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\FreeBox.exe"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,FreeBox}"; Flags: nowait postinstall skipifsilent

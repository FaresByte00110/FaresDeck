; Fares Deck — Inno Setup installer script.
; One script for all three builds; the CI passes defines on the command line:
;   iscc /DAppExe=FaresDeck-Win7-x86.exe /DAppArch=x86 /DSetupName=FaresDeck-Win7-x86-Setup packaging\fares_deck.iss
;   iscc /DAppExe=FaresDeck-Win7-x64.exe /DAppArch=x64 /DSetupName=FaresDeck-Win7-x64-Setup packaging\fares_deck.iss
;   iscc /DAppExe=FaresDeck-Win11-x64.exe /DAppArch=x64 /DSetupName=FaresDeck-Win11-x64-Setup packaging\fares_deck.iss
; Defaults build the Windows 11 64-bit installer.

#ifndef AppExe
  #define AppExe "FaresDeck-Win11-x64.exe"
#endif
#ifndef AppArch
  #define AppArch "x64"
#endif
#ifndef SetupName
  #define SetupName "FaresDeck-Win11-x64-Setup"
#endif

#define MyAppName "Fares Deck"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Fares"
#define MyAppURL "https://github.com/FaresByte00110/FaresDeck"

[Setup]
AppId={{3F4A1E2B-7C8D-4A5E-9B1F-8A2C4D6E0F12}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename={#SetupName}
SetupIconFile=icon.ico
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
#if AppArch == "x64"
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
#endif
MinVersion=6.1sp1

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startup"; Description: "Start Fares Deck with Windows"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
Name: "{userstartup}\{#MyAppName}"; Filename: "{app}\{#AppExe}"; Tasks: startup

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

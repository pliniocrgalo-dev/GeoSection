#define MyAppName "GeoSection"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "GeoSection"
#define MyAppExeName "GeoSection.exe"

[Setup]
AppId={{B7B2B51C-44F8-4E5D-9A31-4C6D2D8B10A1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\GeoSection
DefaultGroupName=GeoSection
OutputDir=..\dist-installer
OutputBaseFilename=GeoSection-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\assets\geosection_icon.ico
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Área de Trabalho"; GroupDescription: "Atalhos adicionais:"; Flags: unchecked

[Files]
Source: "..\dist\GeoSection\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\GeoSection"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\GeoSection"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir GeoSection"; Flags: postinstall nowait skipifsilent

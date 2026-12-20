; Instalador do Paradgma (Inno Setup 6).
; Gerado pelo scripts/build_release.py, que passa AppVersion, SourceDir e OutputDir.
;
; Instala só para o usuário atual (sem pedir administrador), em
; %LOCALAPPDATA%\Programs\Paradgma. Os dados e o config.toml ficam em
; %APPDATA%\Paradgma e continuam lá ao desinstalar.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\dist\Paradgma"
#endif
#ifndef OutputDir
  #define OutputDir "..\release"
#endif

[Setup]
AppId={{6F1D6A3B-7C2E-4F4B-9B1A-5D0C2E7A9F11}
AppName=Paradgma
AppVersion={#AppVersion}
AppVerName=Paradgma {#AppVersion}
AppPublisher=Paradgma
AppPublisherURL=https://github.com/Aspael/ParadgmaControll
AppSupportURL=https://github.com/Aspael/ParadgmaControll/issues
DefaultDirName={localappdata}\Programs\Paradgma
DefaultGroupName=Paradgma
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#OutputDir}
OutputBaseFilename=Paradgma-{#AppVersion}-setup
SetupIconFile=..\api\app\desktop\assets\paradgma.ico
UninstallDisplayIcon={app}\Paradgma.exe
UninstallDisplayName=Paradgma
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "pt_br"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
pt_br.AutoStart=Iniciar o Paradgma com o Windows (só na bandeja)
en.AutoStart=Start Paradgma with Windows (tray only)
pt_br.Launch=Abrir o Paradgma agora
en.Launch=Open Paradgma now

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "autostart"; Description: "{cm:AutoStart}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Paradgma"; Filename: "{app}\Paradgma.exe"
Name: "{autodesktop}\Paradgma"; Filename: "{app}\Paradgma.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Paradgma"; \
  ValueData: """{app}\Paradgma.exe"" --minimized"; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{app}\Paradgma.exe"; Description: "{cm:Launch}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /T /IM Paradgma.exe"; Flags: runhidden; RunOnceId: "StopParadgma"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  { O painel pode ter ligado "Iniciar com o Windows" depois da instalação. }
  if CurUninstallStep = usPostUninstall then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Paradgma');
end;

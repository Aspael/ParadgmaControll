; Instalador do Paradgma (Inno Setup 6.7 ou mais novo).
; Gerado pelo scripts/build_release.py, que passa AppVersion, SourceDir e OutputDir.
;
; Instala só para o usuário atual (sem pedir administrador), em
; %LOCALAPPDATA%\Programs\Paradgma. Os dados e o config.toml ficam em
; %APPDATA%\Paradgma e continuam lá ao desinstalar.
;
; As imagens de packaging\installer são geradas por scripts/build_installer_art.py.
; Para testar sem mexer no Paradgma já instalado, passe outro AppName e AppGuid.

#if Ver < 0x06070000
  #error Use o Inno Setup 6.7 ou mais novo: https://jrsoftware.org/isdl.php
#endif

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\dist\Paradgma"
#endif
#ifndef OutputDir
  #define OutputDir "..\release"
#endif
#ifndef AppName
  #define AppName "Paradgma"
#endif
; Tema próprio, claro ou escuro conforme o Windows, em vez das cores do sistema.
#ifndef Style
  #define Style "modern dynamic windows11"
#endif
#ifndef AppGuid
  #define AppGuid "6F1D6A3B-7C2E-4F4B-9B1A-5D0C2E7A9F11"
#endif

[Setup]
AppId={{{#AppGuid}}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Paradgma
AppPublisherURL=https://github.com/Aspael/ParadgmaControll
AppSupportURL=https://github.com/Aspael/ParadgmaControll/issues
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableWelcomePage=no
PrivilegesRequired=lowest
OutputDir={#OutputDir}
OutputBaseFilename={#AppName}-{#AppVersion}-setup
SetupIconFile=..\api\app\desktop\assets\paradgma.ico
UninstallDisplayIcon={app}\{#AppName}.exe
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle={#Style}
WizardSizePercent=140,125
WizardImageFile=installer\boas-vindas-100.png,installer\boas-vindas-150.png,installer\boas-vindas-200.png
WizardImageFileDynamicDark=installer\boas-vindas-100.png,installer\boas-vindas-150.png,installer\boas-vindas-200.png
WizardSmallImageFile=installer\logo-100.png,installer\logo-150.png,installer\logo-200.png
WizardSmallImageFileDynamicDark=installer\logo-100.png,installer\logo-150.png,installer\logo-200.png
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "pt_br"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Messages]
; Usadas quando o unins000.exe é aberto direto, sem as telas do Paradgma.
pt_br.UninstalledAll=O %1 foi removido deste PC. Até a próxima!
en.UninstalledAll=%1 was removed from this PC. See you next time!

[CustomMessages]
pt_br.AutoStart=Iniciar o Paradgma com o Windows (só na bandeja)
en.AutoStart=Start Paradgma with Windows (tray only)
pt_br.Launch=Abrir o Paradgma agora
en.Launch=Open Paradgma now

pt_br.WelcomeTitle=Boas-vindas ao Paradgma
en.WelcomeTitle=Welcome to Paradgma
pt_br.WelcomeText=O seu computador, no bolso. Veja o que dá para fazer pelo celular:
en.WelcomeText=Your computer, in your pocket. Here is what you can do from your phone:

pt_br.saudeTitle=Saúde do PC
en.saudeTitle=PC health
pt_br.saudeText=CPU, memória, disco, bateria e temperatura.
en.saudeText=CPU, memory, disk, battery and temperature.
pt_br.programasTitle=Programas
en.programasTitle=Programs
pt_br.programasText=Abra o que precisa e feche o que travou.
en.programasText=Open what you need and close what is stuck.
pt_br.telaTitle=Tela ao vivo
en.telaTitle=Live screen
pt_br.telaText=Veja a tela do PC e converse com quem está nele.
en.telaText=See the PC screen and chat with whoever is there.
pt_br.iaTitle=Integrações de IA
en.iaTitle=AI integrations
pt_br.iaText=Converse com Claude Code, Codex e Ollama, ou monte um plano.
en.iaText=Chat with Claude Code, Codex and Ollama, or build a plan.
pt_br.comandosTitle=Comandos rápidos
en.comandosTitle=Quick commands
pt_br.comandosText=Volume, bloquear, capturar, suspender e desligar.
en.comandosText=Volume, lock, screenshot, sleep and shut down.
pt_br.seguroTitle=Seguro por padrão
en.seguroTitle=Secure by default
pt_br.seguroText=Só os seus celulares, pelo Tailscale ou por uma VPS sua.
en.seguroText=Only your phones, through Tailscale or your own VPS.

pt_br.Installing=INSTALANDO O PARADGMA
en.Installing=INSTALLING PARADGMA

pt_br.DoneTitle=Tudo pronto!
en.DoneTitle=All set!
pt_br.DoneText=O Paradgma já está neste PC. Para usar no celular:%n%n1.  Instale o Tailscale no PC e no celular, com a mesma conta.%n%n2.  No painel do Paradgma, clique em Conectar celular.%n%n3.  Aponte a câmera do celular para o QR Code.
en.DoneText=Paradgma is on this PC. To use it on your phone:%n%n1.  Install Tailscale on the PC and the phone, with the same account.%n%n2.  In the Paradgma panel, click Conectar celular (Connect phone).%n%n3.  Point the phone camera at the QR code.

pt_br.DoneTextVps=O Paradgma já está neste PC. Para usar com a sua VPS:%n%n1.  Monte a VPS com os arquivos do Paradgma-{#AppVersion}-vps.zip, que está na página de download.%n%n2.  No painel, em Servidor, escolha VPS própria. O guia abre por lá.%n%n3.  Em Conectar celular, aponte a câmera para o QR Code.
en.DoneTextVps=Paradgma is on this PC. To use it with your own VPS:%n%n1.  Set up the VPS with the files in Paradgma-{#AppVersion}-vps.zip, on the download page.%n%n2.  In the panel, under Servidor (Server), choose VPS própria. The guide opens from there.%n%n3.  In Conectar celular (Connect phone), point the camera at the QR code.

pt_br.ConnTitle=Conexão com o celular
en.ConnTitle=Phone connection
pt_br.ConnSub=Como o celular vai chegar a este PC?
en.ConnSub=How will your phone reach this PC?
pt_br.ConnText=Nos dois casos o PC não fica exposto na internet. Dá para trocar depois no painel, em Servidor. Esta escolha só muda os próximos passos: uma conexão já configurada continua igual.
en.ConnText=Either way, the PC is not exposed to the internet. You can change it later in the panel, under Servidor (Server). This choice only changes the next steps: a connection already set up stays as it is.
pt_br.ConnTailscale=Tailscale (recomendado): conta gratuita, pronto em alguns minutos
en.ConnTailscale=Tailscale (recommended): free account, ready in a few minutes
pt_br.ConnVps=VPS própria: um servidor e um domínio seus, com WireGuard
en.ConnVps=Your own VPS: your own server and domain, with WireGuard

pt_br.ByeAskTitle=Desinstalar o Paradgma?
en.ByeAskTitle=Uninstall Paradgma?
pt_br.ByeAskText=O programa, os atalhos e o início com o Windows serão removidos, e o celular deixa de controlar este PC.%n%nSuas configurações e aparelhos pareados continuam salvos em %APPDATA%\Paradgma, caso queira voltar.
en.ByeAskText=The program, its shortcuts and the Windows startup entry will be removed, and your phone will no longer control this PC.%n%nYour settings and paired devices stay saved in %APPDATA%\Paradgma in case you come back.
pt_br.ByeAskYes=Desinstalar
en.ByeAskYes=Uninstall
pt_br.ByeAskNo=Continuar usando
en.ByeAskNo=Keep using it
pt_br.ByeRunning=Desinstalando o Paradgma
en.ByeRunning=Uninstalling Paradgma
pt_br.ByeTitle=Até a próxima!
en.ByeTitle=See you next time!
pt_br.ByeText=O Paradgma foi removido deste PC. Obrigado por usar!%n%nSe quiser voltar, é só instalar de novo: suas configurações e aparelhos pareados continuam salvos em %APPDATA%\Paradgma.
en.ByeText=Paradgma was removed from this PC. Thanks for using it!%n%nIf you want to come back, just install it again: your settings and paired devices are still saved in %APPDATA%\Paradgma.
pt_br.ByeClose=Fechar
en.ByeClose=Close

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "autostart"; Description: "{cm:AutoStart}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; Primeiro as imagens das telas: assim abrem rápido, sem descompactar o resto.
Source: "installer\*.png"; Flags: dontcopy
Source: "installer\desinstalar-*.png"; DestDir: "{app}\uninstall"; Flags: ignoreversion
Source: "installer\ate-a-proxima-*.png"; DestDir: "{app}\uninstall"; Flags: ignoreversion
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppName}.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#AppName}"; \
  ValueData: """{app}\{#AppName}.exe"" --minimized"; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#AppName}.exe"; Parameters: "{code:LaunchParams}"; Description: "{cm:Launch}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /T /IM {#AppName}.exe"; Flags: runhidden; RunOnceId: "StopParadgma"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Code]
const
  { Cores do tema claro (app/src/app/globals.css), em BGR. }
  COLOR_TEXT = $1B1818;
  COLOR_MUTED = $5B5252;
  COLOR_ACCENT = $2F12C4;

  ART_WIDTH = 236;
  ART_HEIGHT = 404;
  TEXT_LEFT = 268;
  TEXT_WIDTH = 396;
  FEATURES = 6;
  SLIDE_MS = 1200;

  { Vai no UninstallString: /SILENT tira as perguntas padrão do Inno e
    /TELAS mostra as nossas no lugar. }
  UNINSTALL_PARAMS = '/SILENT /TELAS';

var
  ConnPage: TInputOptionWizardPage;
  InstallPanel: TPanel;
  Slides: array of TBitmapImage;
  Dots: array of TNewStaticText;
  SlideTitle, SlideText: TNewStaticText;
  SlideIndex: Integer;
  SlideSince: DWORD;
  ByeForm: TSetupForm;
  Removed: Boolean;

function GetTickCount: DWORD;
  external 'GetTickCount@kernel32.dll stdcall';

function FeatureName(Index: Integer): String;
begin
  case Index of
    0: Result := 'saude';
    1: Result := 'programas';
    2: Result := 'tela';
    3: Result := 'ia';
    4: Result := 'comandos';
  else
    Result := 'seguro';
  end;
end;

{ Imagem na escala da tela: 100, 150 ou 200%. }
function ScaledFile(const Name: String): String;
begin
  if ScaleX(100) <= 100 then
    Result := Name + '-100.png'
  else if ScaleX(100) <= 150 then
    Result := Name + '-150.png'
  else
    Result := Name + '-200.png';
end;

{ Uma imagem que falta não pode impedir a instalação nem a desinstalação. }
procedure LoadArt(Image: TBitmapImage; const Name: String);
var
  Path: String;
begin
  try
    if IsUninstaller then
      Path := ExpandConstant('{app}\uninstall\') + ScaledFile(Name)
    else begin
      ExtractTemporaryFile(ScaledFile(Name));
      Path := ExpandConstant('{tmp}\') + ScaledFile(Name);
    end;
    Image.PngImage.LoadFromFile(Path);
  except
    Log('Imagem ' + Name + ': ' + GetExceptionMessage);
  end;
end;

function AddArt(Parent: TWinControl; const Name: String; Left, Top, Width, Height: Integer): TBitmapImage;
begin
  Result := TBitmapImage.Create(Parent);
  Result.Parent := Parent;
  Result.Stretch := True;
  Result.SetBounds(ScaleX(Left), ScaleY(Top), ScaleX(Width), ScaleY(Height));
  LoadArt(Result, Name);
end;

{ No escuro e no alto contraste vale a cor de texto do próprio tema. }
function ThemeColor(Light: Integer): Integer;
begin
  if IsDarkInstallMode or HighContrastActive then
    Result := clWindowText
  else
    Result := Light;
end;

procedure StyleText(Text: TNewStaticText; Left, Top, Width, Height, Size, Color: Integer; const FontName: String);
begin
  Text.AutoSize := False;
  Text.WordWrap := True;
  Text.SetBounds(ScaleX(Left), ScaleY(Top), ScaleX(Width), ScaleY(Height));
  Text.Font.Name := FontName;
  Text.Font.Size := Size;
  Text.Font.Style := [];
  Text.Font.Color := ThemeColor(Color);
end;

function AddText(Parent: TWinControl; const Caption: String; Left, Top, Width, Height, Size, Color: Integer; const FontName: String): TNewStaticText;
begin
  Result := TNewStaticText.Create(Parent);
  Result.Parent := Parent;
  StyleText(Result, Left, Top, Width, Height, Size, Color, FontName);
  Result.ShowAccelChar := False;
  Result.Caption := Caption;
end;

procedure StyleTitle(Text: TNewStaticText; Top: Integer);
begin
  StyleText(Text, TEXT_LEFT, Top, TEXT_WIDTH, 38, 18, COLOR_TEXT, 'Segoe UI Semibold');
end;

{ ---------- Instalação ---------- }

procedure BuildWelcome;
var
  I, Top: Integer;
  Page: TNewNotebookPage;
begin
  Page := WizardForm.WelcomePage;
  WizardForm.WizardBitmapImage.SetBounds(0, 0, ScaleX(ART_WIDTH), Page.Height);
  WizardForm.WizardBitmapImage.Stretch := True;

  StyleTitle(WizardForm.WelcomeLabel1, 22);
  WizardForm.WelcomeLabel1.Caption := CustomMessage('WelcomeTitle');
  StyleText(WizardForm.WelcomeLabel2, TEXT_LEFT, 62, TEXT_WIDTH, 22, 9, COLOR_MUTED, 'Segoe UI');
  WizardForm.WelcomeLabel2.Caption := CustomMessage('WelcomeText');

  for I := 0 to FEATURES - 1 do begin
    Top := 100 + I * 49;
    AddArt(Page, 'icone-' + FeatureName(I), TEXT_LEFT, Top, 34, 34);
    AddText(Page, CustomMessage(FeatureName(I) + 'Title'), TEXT_LEFT + 48, Top - 2, TEXT_WIDTH - 48, 19, 10, COLOR_TEXT, 'Segoe UI Semibold');
    AddText(Page, CustomMessage(FeatureName(I) + 'Text'), TEXT_LEFT + 48, Top + 17, TEXT_WIDTH - 48, 18, 9, COLOR_MUTED, 'Segoe UI');
  end;
end;

procedure ShowSlide(Index: Integer);
var
  I: Integer;
begin
  SlideIndex := Index;
  SlideSince := GetTickCount;
  Slides[Index].Visible := True;
  for I := 0 to FEATURES - 1 do begin
    if I <> Index then
      Slides[I].Visible := False;
    if I = Index then
      Dots[I].Caption := #$25CF
    else
      Dots[I].Caption := #$25CB;
  end;
  SlideTitle.Caption := CustomMessage(FeatureName(Index) + 'Title');
  SlideText.Caption := CustomMessage(FeatureName(Index) + 'Text');
end;

{ Cobre a página "Instalando" com uma apresentação das funcionalidades. }
procedure BuildInstalling;
var
  I: Integer;
begin
  InstallPanel := TPanel.Create(WizardForm);
  InstallPanel.Parent := WizardForm.InnerPage;
  InstallPanel.SetBounds(0, 0, WizardForm.InnerPage.Width, WizardForm.InnerPage.Height);
  InstallPanel.BevelOuter := bvNone;
  InstallPanel.ParentBackground := False;
  InstallPanel.Color := clWindow;
  InstallPanel.Visible := False;

  SetArrayLength(Slides, FEATURES);
  SetArrayLength(Dots, FEATURES);
  for I := 0 to FEATURES - 1 do begin
    Slides[I] := AddArt(InstallPanel, 'slide-' + FeatureName(I), 0, 0, ART_WIDTH, ART_HEIGHT);
    Dots[I] := AddText(InstallPanel, #$25CB, TEXT_LEFT + I * 18, 226, 16, 20, 10, COLOR_ACCENT, 'Segoe UI Symbol');
  end;
  AddText(InstallPanel, CustomMessage('Installing'), TEXT_LEFT, 92, TEXT_WIDTH, 18, 9, COLOR_ACCENT, 'Segoe UI Semibold');
  SlideTitle := AddText(InstallPanel, '', TEXT_LEFT, 116, TEXT_WIDTH, 40, 20, COLOR_TEXT, 'Segoe UI Semibold');
  SlideText := AddText(InstallPanel, '', TEXT_LEFT, 164, TEXT_WIDTH, 50, 11, COLOR_MUTED, 'Segoe UI');

  WizardForm.StatusLabel.Parent := InstallPanel;
  StyleText(WizardForm.StatusLabel, TEXT_LEFT, 318, TEXT_WIDTH, 20, 9, COLOR_MUTED, 'Segoe UI');
  WizardForm.ProgressGauge.Parent := InstallPanel;
  WizardForm.ProgressGauge.SetBounds(ScaleX(TEXT_LEFT), ScaleY(342), ScaleX(TEXT_WIDTH), ScaleY(14));
  WizardForm.FilenameLabel.Visible := False;
  ShowSlide(0);
end;

procedure BuildFinished;
begin
  WizardForm.WizardBitmapImage2.SetBounds(0, 0, ScaleX(ART_WIDTH), WizardForm.FinishedPage.Height);
  WizardForm.WizardBitmapImage2.Stretch := True;
  LoadArt(WizardForm.WizardBitmapImage2, 'pronto');
  StyleTitle(WizardForm.FinishedHeadingLabel, 44);
  { Fora de cima da arte desde já: senão um pedaço dela fica no fundo da lista. }
  WizardForm.RunList.Left := ScaleX(TEXT_LEFT);
end;

{ Só muda as instruções do fim e a tela em que o painel abre: quem grava a
  conexão é o painel. }
procedure BuildConnection;
begin
  ConnPage := CreateInputOptionPage(wpSelectTasks, CustomMessage('ConnTitle'), CustomMessage('ConnSub'),
    CustomMessage('ConnText'), True, False);
  ConnPage.Add(CustomMessage('ConnTailscale'));
  ConnPage.Add(CustomMessage('ConnVps'));
  ConnPage.SelectedValueIndex := StrToIntDef(GetPreviousData('Connection', '0'), 0);
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'Connection', IntToStr(ConnPage.SelectedValueIndex));
end;

function LaunchParams(Param: String): String;
begin
  if ConnPage.SelectedValueIndex = 1 then
    Result := 'desktop --section server'
  else
    Result := '';
end;

procedure InitializeWizard;
begin
  BuildConnection;
  BuildWelcome;
  BuildInstalling;
  BuildFinished;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  InstallPanel.Visible := CurPageID = wpInstalling;
  if InstallPanel.Visible then begin
    InstallPanel.BringToFront;
    ShowSlide(0);
  end;
  { Se o Windows precisar reiniciar, fica o texto do próprio Inno. }
  if (CurPageID = wpFinished) and not WizardForm.YesRadio.Visible then begin
    WizardForm.FinishedHeadingLabel.Caption := CustomMessage('DoneTitle');
    StyleText(WizardForm.FinishedLabel, TEXT_LEFT, 92, TEXT_WIDTH, 160, 10, COLOR_MUTED, 'Segoe UI');
    if ConnPage.SelectedValueIndex = 1 then
      WizardForm.FinishedLabel.Caption := CustomMessage('DoneTextVps')
    else
      WizardForm.FinishedLabel.Caption := CustomMessage('DoneText');
    WizardForm.RunList.SetBounds(ScaleX(TEXT_LEFT), ScaleY(274), ScaleX(TEXT_WIDTH), ScaleY(60));
  end;
end;

procedure CurInstallProgressChanged(CurProgress, MaxProgress: Integer);
begin
  if GetTickCount - SlideSince >= SLIDE_MS then
    ShowSlide((SlideIndex + 1) mod FEATURES);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Key: String;
begin
  { "Aplicativos instalados" do Windows abre as telas do Paradgma. O
    QuietUninstallString do Inno continua sem perguntar nada. }
  if CurStep = ssPostInstall then begin
    Key := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{' + '{#AppGuid}' + '}_is1';
    if RegValueExists(HKEY_CURRENT_USER, Key, 'UninstallString') then
      RegWriteStringValue(HKEY_CURRENT_USER, Key, 'UninstallString',
        '"' + ExpandConstant('{uninstallexe}') + '" ' + UNINSTALL_PARAMS);
  end;
end;

{ ---------- Desinstalação ---------- }

function WithScreens: Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), '/TELAS') = 0 then
      Result := True;
end;

function CreateByeForm(const Art, Title, Text: String): TSetupForm;
begin
  Result := CreateCustomForm(ScaleX(696), ScaleY(ART_HEIGHT), True, True);
  Result.Caption := '{#AppName}';
  Result.Color := clWindow;
  Result.Position := poScreenCenter;
  AddArt(Result, Art, 0, 0, ART_WIDTH, ART_HEIGHT);
  StyleTitle(AddText(Result, Title, 0, 0, 0, 0, 9, COLOR_TEXT, 'Segoe UI'), 84);
  AddText(Result, Text, TEXT_LEFT, 134, TEXT_WIDTH, 130, 10, COLOR_MUTED, 'Segoe UI');
end;

function AddButton(Form: TSetupForm; const Caption: String; Left, Width, ModalResult: Integer): TNewButton;
begin
  Result := TNewButton.Create(Form);
  Result.Parent := Form;
  Result.Caption := Caption;
  Result.SetBounds(ScaleX(Left), ScaleY(350), ScaleX(Width), ScaleY(30));
  Result.ModalResult := ModalResult;
end;

function AskUninstall: Boolean;
var
  Form: TSetupForm;
  Keep: TNewButton;
begin
  Form := CreateByeForm('desinstalar', CustomMessage('ByeAskTitle'), CustomMessage('ByeAskText'));
  try
    Keep := AddButton(Form, CustomMessage('ByeAskNo'), 544, 128, mrCancel);
    Keep.Default := True;
    Keep.Cancel := True;
    AddButton(Form, CustomMessage('ByeAskYes'), 424, 112, mrOk);
    Form.ActiveControl := Keep;
    Result := Form.ShowModal = mrOk;
  finally
    Form.Free;
  end;
end;

function InitializeUninstall: Boolean;
var
  Close: TNewButton;
begin
  Result := True;
  if not WithScreens then
    Exit;
  Result := AskUninstall;
  if Result then begin
    { Montada agora porque as imagens somem junto com o programa. }
    ByeForm := CreateByeForm('ate-a-proxima', CustomMessage('ByeTitle'), CustomMessage('ByeText'));
    Close := AddButton(ByeForm, CustomMessage('ByeClose'), 560, 112, mrOk);
    Close.Default := True;
    Close.Cancel := True;
    ByeForm.ActiveControl := Close;
  end;
end;

procedure InitializeUninstallProgressForm;
var
  Form: TUninstallProgressForm;
  Panel: TPanel;
begin
  if not WithScreens then
    Exit;
  Form := UninstallProgressForm;
  Form.ClientWidth := ScaleX(696);
  Form.ClientHeight := ScaleY(ART_HEIGHT);
  Form.Position := poScreenCenter;
  Panel := TPanel.Create(Form);
  Panel.Parent := Form;
  Panel.SetBounds(0, 0, Form.ClientWidth, Form.ClientHeight);
  Panel.BevelOuter := bvNone;
  Panel.ParentBackground := False;
  Panel.Color := clWindow;
  AddArt(Panel, 'desinstalar', 0, 0, ART_WIDTH, ART_HEIGHT);
  StyleTitle(AddText(Panel, CustomMessage('ByeRunning'), 0, 0, 0, 0, 9, COLOR_TEXT, 'Segoe UI'), 132);
  Form.StatusLabel.Parent := Panel;
  StyleText(Form.StatusLabel, TEXT_LEFT, 180, TEXT_WIDTH, 40, 9, COLOR_MUTED, 'Segoe UI');
  Form.ProgressBar.Parent := Panel;
  Form.ProgressBar.SetBounds(ScaleX(TEXT_LEFT), ScaleY(228), ScaleX(TEXT_WIDTH), ScaleY(14));
  Panel.BringToFront;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  { O painel pode ter ligado "Iniciar com o Windows" depois da instalação. }
  if CurUninstallStep = usPostUninstall then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', '{#AppName}');
  if CurUninstallStep = usDone then
    Removed := True;
end;

procedure DeinitializeUninstall;
begin
  if Removed and (ByeForm <> nil) then
    ByeForm.ShowModal;
end;

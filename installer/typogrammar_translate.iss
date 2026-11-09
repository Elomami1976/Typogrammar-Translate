; Inno Setup 6 script for TypoGrammar Translate 1.0.0
; Build: ISCC.exe /DSourceDir=<pyinstaller dist folder> /DOutputDir=<out> installer\typogrammar_translate.iss

#define AppName "TypoGrammar Translate"
#define AppVersion "1.0.0"
#define AppPublisher "TypoGrammar"
#define AppURL "https://typogrammar.com"
#define AppExe "TypoGrammarTranslate.exe"
#ifndef SourceDir
  #define SourceDir "..\build-output\dist\TypoGrammarTranslate"
#endif
#ifndef OutputDir
  #define OutputDir "..\build-output\installer"
#endif

[Setup]
AppId={{6F1C2B9E-3A57-4C1E-9E7A-7B2C4D8E1F30}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL=https://github.com/Elomami1976/Typogrammar-Translate/issues
AppUpdatesURL=https://github.com/Elomami1976/Typogrammar-Translate/releases
AppCopyright=Copyright (c) 2026 TypoGrammar
VersionInfoVersion=1.0.0.0
VersionInfoProductName={#AppName}
VersionInfoDescription={#AppName} Setup
DefaultDirName={autopf}\TypoGrammar Translate
DefaultGroupName=TypoGrammar Translate
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
OutputDir={#OutputDir}
OutputBaseFilename=TypoGrammarTranslate-{#AppVersion}-Setup-x64
SetupIconFile=..\src\typogrammar_translate\resources\icons\app_icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog
AppMutex=TypoGrammarTranslate.SingleInstance
CloseApplications=yes
RestartApplications=no
ChangesAssociations=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "TypoGrammar.Translate.1"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon; AppUserModelID: "TypoGrammar.Translate.1"

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Files the app may create next to itself (normally none).
Type: filesandordirs; Name: "{app}\__pycache__"

[Code]
const
  DataSubDir = 'TypoGrammar\Translate';

function UserDataDir(): String;
begin
  Result := ExpandConstant('{localappdata}\') + DataSubDir;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
  Answer: Integer;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := UserDataDir();
    if not DirExists(DataDir) then
      exit;
    if UninstallSilent() then
      exit; { silent uninstall keeps downloaded models and settings }
    Answer := MsgBox(
      'Do you also want to delete your downloaded language models and settings?' + #13#10 + #13#10 +
      DataDir + #13#10 + #13#10 +
      'Choose No to keep them for a future installation.' + #13#10 +
      'Models stored in a custom folder chosen in Settings are not removed.',
      mbConfirmation, MB_YESNO or MB_DEFBUTTON2);
    if Answer = IDYES then
    begin
      if not DelTree(DataDir, True, True, True) then
        MsgBox('Some files could not be removed: ' + DataDir, mbError, MB_OK)
      else
        RemoveDir(ExpandConstant('{localappdata}\TypoGrammar'));
    end;
  end;
end;

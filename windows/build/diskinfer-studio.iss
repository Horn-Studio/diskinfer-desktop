; diskinfer Windows Studio installer (Inno Setup 6).
;
; Build flow:
;   1) pwsh -File windows\build\package-studio.ps1 -Version 1.1.0 -KeepStage -NoZip
;   2) ISCC.exe /DAppVersion=1.1.0 windows\build\diskinfer-studio.iss
;
; The installer ships the same runtime tree as the portable package minus the
; full llama.cpp source tree (that stays in the portable zip).

#define AppName "diskinfer Studio"
#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif
#ifndef StageDir
  #define StageDir "..\..\build\pkg-stage-studio"
#endif
#ifndef OutDir
  #define OutDir "..\..\dist"
#endif

[Setup]
AppId={{B7E4F0A2-9C31-4D6E-8A75-2F1C9D3B5E40}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Horn Studio
AppPublisherURL=https://github.com/Horn-Studio/diskinfer-desktop
AppSupportURL=https://github.com/Horn-Studio/diskinfer-desktop
AppUpdatesURL=https://github.com/Horn-Studio/diskinfer-desktop/releases
VersionInfoVersion=1.1.0.0
VersionInfoCompany=Horn Studio
VersionInfoDescription=diskinfer Windows Studio installer
VersionInfoProductName=diskinfer Studio
VersionInfoProductVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName=diskinfer
DisableProgramGroupPage=yes
OutputDir={#OutDir}
OutputBaseFilename=diskinfer-windows-{#AppVersion}-setup
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\bin\disktui.exe
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式 / Create a desktop shortcut"; GroupDescription: "快捷方式:"; Flags: checkedonce

[Files]
Source: "{#StageDir}\studio\*"; DestDir: "{app}\studio"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#StageDir}\bin\*"; DestDir: "{app}\bin"; Flags: ignoreversion
Source: "{#StageDir}\docs\*"; DestDir: "{app}\docs"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#StageDir}\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\UPDATE-{#AppVersion}.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\VERSION.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\diskinfer Studio"; Filename: "{cmd}"; Parameters: "/c ""{app}\studio\start.cmd"""; WorkingDir: "{app}\studio"; IconFilename: "{app}\bin\disktui.exe"; Comment: "启动 diskinfer Studio"
Name: "{group}\引擎 TUI (disktui)"; Filename: "{app}\bin\disktui.exe"; WorkingDir: "{app}\bin"; Comment: "命令行 TUI / API 引擎"
Name: "{group}\README"; Filename: "{app}\README.md"
Name: "{group}\卸载 diskinfer Studio"; Filename: "{uninstallexe}"
Name: "{autodesktop}\diskinfer Studio"; Filename: "{cmd}"; Parameters: "/c ""{app}\studio\start.cmd"""; WorkingDir: "{app}\studio"; IconFilename: "{app}\bin\disktui.exe"; Comment: "启动 diskinfer Studio"; Tasks: desktopicon

[Run]
Filename: "{cmd}"; Parameters: "/c ""{app}\studio\start.cmd"""; WorkingDir: "{app}\studio"; Description: "启动 diskinfer Studio"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: files; Name: "{app}\studio\config.json"
Type: files; Name: "{app}\studio\gateway\admin.json"
Type: files; Name: "{app}\studio\gateway\new-api.exe"
Type: filesandordirs; Name: "{app}\studio\logs"
Type: filesandordirs; Name: "{app}\studio\gateway\data"
Type: dirifempty; Name: "{app}\studio"

[Code]
function PythonAvailable(): Boolean;
var
  ResultCode: Integer;
begin
  Result := Exec(ExpandConstant('{cmd}'), '/c where python >nul 2>nul', '',
                 SW_HIDE, ewWaitUntilTerminated, ResultCode) and (ResultCode = 0);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    if not PythonAvailable() then
      MsgBox('未在 PATH 中找到 Python。' + #13#10 +
             'diskinfer Studio 需要 Python 3.10+ 才能启动；请安装 Python 并勾选 "Add python.exe to PATH"，' +
             '然后重新运行 studio\start.cmd。' + #13#10#13#10 +
             'Python was not found in PATH. diskinfer Studio needs Python 3.10+.',
             mbInformation, MB_OK);
  end;
end;

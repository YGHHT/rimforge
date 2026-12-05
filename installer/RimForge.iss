; RimForge installer — Inno Setup 6+
; Build with: installer\build_installer.ps1
; Requires ..\dist\RimForge.exe (PyInstaller onefile build).

#define MyAppName "RimForge"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "RimForge"
#define MyAppExeName "RimForge.exe"
#define MyAppId "{{8E4C1E7A-5D3B-4C2A-9F61-7B2D4A6C1E90}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
; 安装到用户目录：无需管理员权限，且 data\（设置、快照、密钥）可直接写入。
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=RimForge-{#MyAppVersion}-Setup
SetupIconFile=..\assets\rimforge.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
VersionInfoVersion={#MyAppVersion}.0
VersionInfoProductName={#MyAppName}
VersionInfoCompany={#MyAppPublisher}
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
; 许可证与第三方声明随包分发:MIT 要求保留版权与许可文本
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\docs\licenses\*"; DestDir: "{app}\licenses"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

; rimforge:// 协议(SJMCL deeplink 协作语义):浏览器/外部工具一键唤起导入分享码
[Registry]
Root: HKCU; Subkey: "Software\Classes\rimforge"; ValueType: string; ValueData: "URL:RimForge Protocol"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\rimforge"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKCU; Subkey: "Software\Classes\rimforge\DefaultIcon"; ValueType: string; ValueData: "{app}\{#MyAppExeName},0"
Root: HKCU; Subkey: "Software\Classes\rimforge\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
{ RimForge 的桌面壳依赖 WebView2 Runtime（Win10/11 通常已随 Edge 安装）。
  这里只做提示，不阻止安装，避免离线环境下装不上。 }
function WebView2Present: Boolean;
var
  Bases: array[0..1] of String;
  Base: String;
  FindRec: TFindRec;
  Index: Integer;
begin
  Bases[0] := ExpandConstant('{commonpf32}\Microsoft\EdgeWebView\Application');
  Bases[1] := ExpandConstant('{localappdata}\Microsoft\EdgeWebView\Application');
  Result := False;
  for Index := 0 to 1 do
  begin
    Base := Bases[Index];
    if FindFirst(Base + '\*', FindRec) then
    begin
      try
        repeat
          if (FindRec.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0) and
             (FindRec.Name <> '.') and (FindRec.Name <> '..') and
             FileExists(Base + '\' + FindRec.Name + '\msedgewebview2.exe') then
          begin
            Result := True;
            Exit;
          end;
        until not FindNext(FindRec);
      finally
        FindClose(FindRec);
      end;
    end;
  end;
end;

function InitializeSetup: Boolean;
begin
  Result := True;
  if not WebView2Present then
  begin
    if MsgBox('未检测到 Microsoft WebView2 Runtime。' + #13#10 +
              'RimForge 的界面依赖它，请先安装后再启动。' + #13#10#13#10 +
              '下载地址：https://developer.microsoft.com/microsoft-edge/webview2/' + #13#10#13#10 +
              '仍要继续安装吗？', mbConfirmation, MB_YESNO) = IDNO then
      Result := False;
  end;
end;

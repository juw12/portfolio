; CozyIsland for Windows - per-user installer (no admin rights). build.py compiles it with:
;   iscc /DAppVersion=1.0.0 /DSourceDir=<dist\CozyIsland> /DOutputDir=<dist> /DIconFile=<build\cozyisland.ico> cozyisland.iss
; Installs to %LOCALAPPDATA%\Programs\CozyIsland, adds CozyIsland to the Start menu (and optionally the desktop) and lists it
; in Settings > Apps. The window keeps its data (what you saved in it) in %LOCALAPPDATA%\CozyIsland, which
; uninstalling leaves in place so a reinstall finds it again.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "dist\CozyIsland"
#endif
#ifndef OutputDir
  #define OutputDir "dist"
#endif
#ifndef IconFile
  #define IconFile "build\cozyisland.ico"
#endif

[Setup]
AppId={{514E38C8-EDF0-5156-9180-82B6DC3134B8}
AppName=CozyIsland
AppVersion={#AppVersion}
AppVerName=CozyIsland {#AppVersion}
AppPublisher=Juwen Lie
AppPublisherURL=https://juw12.github.io/portfolio/cozy-island/
AppSupportURL=https://github.com/juw12/portfolio
DefaultDirName={autopf}\CozyIsland
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#OutputDir}
OutputBaseFilename=CozyIsland-Windows-Setup
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\CozyIsland.exe
UninstallDisplayName=CozyIsland
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=no
SetupLogging=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\CozyIsland"; Filename: "{app}\CozyIsland.exe"; Comment: "A cozy 3D island for laptop workers: fish, garden"
Name: "{userdesktop}\CozyIsland"; Filename: "{app}\CozyIsland.exe"; Comment: "A cozy 3D island for laptop workers: fish, garden"; Tasks: desktopicon

[Run]
Filename: "{app}\CozyIsland.exe"; Description: "{cm:LaunchProgram,CozyIsland}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\CozyIsland.exe"; Parameters: "--stop"; Flags: runhidden waituntilterminated; RunOnceId: "StopCozyIsland"

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  Result := '';
  { Updating: close an open CozyIsland window first so its files can be replaced. }
  if FileExists(ExpandConstant('{app}\CozyIsland.exe')) then
    Exec(ExpandConstant('{app}\CozyIsland.exe'), '--stop', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Attempt: Integer;
  Folder: String;
begin
  { CozyIsland.exe ran from this folder a moment ago (--stop above, or a window that was just closed). Windows can
    hold its runtime files for a second or two after it ends, and they would stay behind. Try again for up to
    ten seconds. Only the app's own _internal folder is removed this way, never anything else in the folder;
    what a person saved is kept outside this folder and stays. }
  if CurUninstallStep <> usPostUninstall then
    Exit;
  Folder := ExpandConstant('{app}');
  for Attempt := 1 to 20 do
  begin
    if not DirExists(Folder) then
      Break;
    Sleep(500);
    DelTree(Folder + '\_internal', True, True, True);
    RemoveDir(Folder);
  end;
end;

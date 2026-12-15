; SPDX-License-Identifier: MIT
; Copyright (c) 2026 André (RF-FLEX)
; RF-FLEX CPS setup for Windows (Inno Setup 6). The build passes:
;   /DAppVersion=1.0.0  /DTag=rf-flex-YYYY-MM-DD-xxxxxxxx  /DSrc=<folder with app\, site\, driver\, licenses\>
; One setup: the app with its own Python (PyInstaller), the newest site with its firmware, the shortcuts and the
; WinUSB driver for the radio's update mode (0483:DF11, the STM32 bootloader), installed with libwdi's wdi-simple.

#define AppName "RF-FLEX CPS"

[Setup]
AppId={{6B1F3C2E-8A4D-4F57-9E0B-2D7A51C3F9A1}
AppName={#AppName}
AppVersion={#AppVersion} ({#Tag})
AppVerName={#AppName} {#AppVersion}
AppPublisher=RF-FLEX
AppPublisherURL=https://github.com/mattencode/rf-flex
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#Src}\out
OutputBaseFilename=RF-FLEX-CPS-Setup-{#Tag}
SetupIconFile={#Src}\app\rf-flex.ico
UninstallDisplayIcon={app}\RF-FLEX CPS.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
LicenseFile={#Src}\licenses\LICENSE-RF-FLEX

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "driver"; Description: "Install the USB driver for the radio's update mode (WinUSB)"; GroupDescription: "Radio:"
Name: "desktopicon"; Description: "Make a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "{#Src}\app\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Src}\site\*.zip"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Src}\driver\wdi-simple.exe"; DestDir: "{app}\driver"; Flags: ignoreversion
Source: "{#Src}\licenses\*"; DestDir: "{app}\licenses"; Flags: ignoreversion recursesubdirs

[InstallDelete]
; the site of an older setup: the app keeps its unpacked copy in %LOCALAPPDATA%\RF-FLEX-CPS
Type: files; Name: "{app}\rf-flex-cps-site-*.zip"

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\RF-FLEX CPS.exe"; AppUserModelID: "RFFLEX.CPS"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\RF-FLEX CPS.exe"; AppUserModelID: "RFFLEX.CPS"; Tasks: desktopicon

[Run]
Filename: "{app}\RF-FLEX CPS.exe"; Description: "Start {#AppName}"; Flags: postinstall nowait skipifsilent runasoriginaluser

[UninstallDelete]
Type: filesandordirs; Name: "{app}\driver\files"

[Code]
// The driver: installed for a plugged-in radio in update mode, or staged for the next time one is plugged in.
// A failure does not stop the setup: the app works, and the README says how to install the driver with Zadig.
procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('driver') then
  begin
    WizardForm.StatusLabel.Caption := 'Installing the USB driver for the radio''s update mode...';
    if not Exec(ExpandConstant('{app}\driver\wdi-simple.exe'),
      ExpandConstant('--vid 0x0483 --pid 0xDF11 --type 0 --name "STM32 BOOTLOADER" --dest "{app}\driver\files" --timeout 120000 --silent'),
      '', SW_HIDE, ewWaitUntilTerminated, Code) or (Code <> 0) then
      SuppressibleMsgBox('The USB driver for the radio''s update mode could not be installed (code ' + IntToStr(Code) + '). ' +
        'RF-FLEX CPS works without it, except in the update mode. To install the driver later, see the README in ' +
        ExpandConstant('{app}') + '.', mbInformation, MB_OK, IDOK);
  end;
end;

; PDF Lite - instalador para Windows (Inno Setup 6)
; Copyright (C) 2026 Miguel González Oreiro <mgoreiro@gmail.com>
; SPDX-License-Identifier: AGPL-3.0-or-later
;
; Compilar:  ISCC /DMyAppVersion=1.0.1 installer.iss   (requiere dist\PDFLite.exe)

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif

#define MyAppName "PDF Lite"
#define MyAppExe "PDFLite.exe"

[Setup]
AppId={{6D0B3C5E-2F4A-4B7E-9C1D-5A8E7F3B2C10}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher=Miguel González Oreiro
AppPublisherURL=https://github.com/mgoreiro/pdflite
AppSupportURL=https://github.com/mgoreiro/pdflite/issues
AppUpdatesURL=https://github.com/mgoreiro/pdflite/releases
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=LICENSE
SetupIconFile=assets\icon.ico
OutputDir=installer_out
OutputBaseFilename=PDFLite-setup-x64-{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Instala solo para el usuario sin pedir administrador, salvo que elija "para todos".
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
UninstallDisplayIcon={app}\{#MyAppExe}
UninstallDisplayName={#MyAppName}

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\{#MyAppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "THIRD_PARTY_LICENSES.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

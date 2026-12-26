; PDF Lite - instalador para Windows (Inno Setup 6)
; Copyright (C) 2026 Miguel González Oreiro <mgoreiro@gmail.com>
; SPDX-License-Identifier: AGPL-3.0-or-later
;
; Compilar:  ISCC /DMyAppVersion=1.0.1 installer.iss   (requiere la carpeta dist_dir\PDFLite generada por PyInstaller con --onedir)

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

[CustomMessages]
spanish.ContextMenuTask=Añadir "Aligerar con PDF Lite" al menú contextual de los PDF
english.ContextMenuTask=Add "Shrink with PDF Lite" to the PDF context menu
spanish.ContextMenuEntry=Aligerar con PDF Lite
english.ContextMenuEntry=Shrink with PDF Lite
spanish.Integration=Integración con Windows:
english.Integration=Windows integration:

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "contextmenu"; Description: "{cm:ContextMenuTask}"; GroupDescription: "{cm:Integration}"

[Registry]
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pdf\shell\PDFLite"; ValueType: string; ValueName: ""; ValueData: "{cm:ContextMenuEntry}"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pdf\shell\PDFLite"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExe}"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pdf\shell\PDFLite\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu

[Files]
Source: "dist_dir\PDFLite\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "THIRD_PARTY_LICENSES.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
// Si el instalador lo lanzó una versión anterior de PDF Lite (actualización automática), heredó
// variables internas de PyInstaller que harían fallar a la app nueva al abrirse
// («Failed to load Python DLL ... _MEI...»). Se eliminan para que arranque limpia.
function SetEnvironmentVariableW(lpName: String; lpValue: Cardinal): Boolean;
  external 'SetEnvironmentVariableW@kernel32.dll stdcall';

function InitializeSetup(): Boolean;
begin
  SetEnvironmentVariableW('_PYI_APPLICATION_HOME_DIR', 0);
  SetEnvironmentVariableW('_PYI_ARCHIVE_FILE', 0);
  SetEnvironmentVariableW('_PYI_PARENT_PROCESS_LEVEL', 0);
  SetEnvironmentVariableW('_PYI_SPLASH_IPC', 0);
  SetEnvironmentVariableW('_MEIPASS2', 0);
  Result := True;
end;
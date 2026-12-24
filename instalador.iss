; -----------------------------------------------------------
; Instalador de "Control de Clientes y Pagos"
; Compilar con: ISCC.exe instalador.iss
; -----------------------------------------------------------

#define MyAppName "Control de Clientes y Pagos"
#define MyAppVersion "1.0.0"
#define MyAppExeName "Control de Clientes y Pagos.exe"

[Setup]
AppId={{85321639-FD34-4CFD-BFE4-F3DA9161E011}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=SITAS
DefaultDirName={autopf}\{#MyAppName}
DisableProgramGroupPage=yes
OutputDir=output_instalador
OutputBaseFilename=Instalador-ControlDeClientesYPagos-1.0.0
SetupIconFile=icono_app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin

[Files]
; El ejecutable de la aplicación (PyInstaller onefile)
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; Atajo en el menú Inicio y en el Escritorio (opcional)
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Run]
; Abrir la aplicación al terminar la instalación
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Languages]
Name: "spanish"; MessagesFile: "Spanish.isl"
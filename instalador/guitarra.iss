; Instalador de Windows para Guitarra Music (Inno Setup 6).
; Se compila automáticamente en GitHub Actions: .github/workflows/instalador.yml

#ifndef Version
  #define Version "1.0.0"
#endif

[Setup]
AppId={{6B8E3D2A-5C1F-4E7B-9A0D-47F1C2B3E9A1}
AppName=Guitarra Music
AppVersion={#Version}
AppVerName=Guitarra Music {#Version}
AppPublisher=Guitarra Music
DefaultDirName={localappdata}\Programs\Guitarra Music
DefaultGroupName=Guitarra Music
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=Instalar_Guitarra_Music
SetupIconFile=guitarra.ico
UninstallDisplayIcon={app}\guitarra.ico
UninstallDisplayName=Guitarra Music
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "escritorio"; Description: "Crear un ícono en el escritorio"; GroupDescription: "Íconos:"

[Files]
Source: "..\build\python\*"; DestDir: "{app}\python"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\guitarra\*"; DestDir: "{app}\app\guitarra"; Excludes: "__pycache__"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "guitarra.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "Guitarra Music.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "Activar tarjeta NVIDIA.bat"; DestDir: "{app}"; Flags: ignoreversion

[InstallDelete]
; Al actualizar, se borra el programa anterior (no la memoria de canciones ni los modelos).
Type: filesandordirs; Name: "{app}\app"

[Icons]
Name: "{autoprograms}\Guitarra Music"; Filename: "{app}\Guitarra Music.bat"; WorkingDir: "{app}"; IconFilename: "{app}\guitarra.ico"; Comment: "Letra y acordes de guitarra desde YouTube"
Name: "{autoprograms}\Activar tarjeta NVIDIA (Guitarra Music)"; Filename: "{app}\Activar tarjeta NVIDIA.bat"; WorkingDir: "{app}"; IconFilename: "{app}\guitarra.ico"
Name: "{autodesktop}\Guitarra Music"; Filename: "{app}\Guitarra Music.bat"; WorkingDir: "{app}"; IconFilename: "{app}\guitarra.ico"; Comment: "Letra y acordes de guitarra desde YouTube"; Tasks: escritorio

[Run]
Filename: "{app}\Guitarra Music.bat"; Description: "Abrir Guitarra Music ahora"; Flags: postinstall nowait skipifsilent shellexec

[UninstallDelete]
; pip agrega archivos al actualizar el descargador: se borra todo lo del programa.
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\app"

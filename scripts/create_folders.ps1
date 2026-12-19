# Estructura vacía para practicar; el ZIP ya contiene todos estos archivos.
# Ejecutar desde la carpeta en la que quieras crear el proyecto.
$root = Join-Path (Get-Location) 'ATLAS'
$folders = @('app', 'app/static', 'tests', 'data', 'scripts')
New-Item -ItemType Directory -Path $root -Force | Out-Null
foreach ($folder in $folders) {
    New-Item -ItemType Directory -Path (Join-Path $root $folder) -Force | Out-Null
}
$files = @('app/__init__.py','app/db.py','app/quality.py','app/agent.py','app/main.py','app/worker.py','app/static/index.html','requirements.txt','.env.example','Dockerfile','compose.yaml','README.md')
foreach ($file in $files) {
    $path = Join-Path $root $file
    if (!(Test-Path $path)) { New-Item -ItemType File -Path $path | Out-Null }
}
Write-Host "Estructura creada sin sobrescribir archivos: $root"

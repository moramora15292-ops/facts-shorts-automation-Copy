$ErrorActionPreference = "Stop"
Write-Host "CPU:" -ForegroundColor Cyan
Get-CimInstance Win32_Processor | Select-Object -ExpandProperty Name
Write-Host "64-bit operating system: $([Environment]::Is64BitOperatingSystem)"
Write-Host "64-bit PowerShell process: $([Environment]::Is64BitProcess)"
Write-Host "Installed memory:"
Get-CimInstance Win32_ComputerSystem | Select-Object @{Name="RAM_GB";Expression={[math]::Round($_.TotalPhysicalMemory / 1GB, 1)}}
Write-Host ""
Write-Host "CTranslate2 prebuilt CPU wheels require x86-64 + SSE4.1. The installer checks this after creating the environment."

# Démo Intune : enregistre un inventaire du poste dans C:\ProgramData\LAB (contexte système).
$dossier = Join-Path $env:ProgramData 'LAB'
New-Item -Path $dossier -ItemType Directory -Force | Out-Null
$os = Get-CimInstance Win32_OperatingSystem
$pc = Get-CimInstance Win32_ComputerSystem
[pscustomobject]@{
    Date       = (Get-Date).ToString('s')
    Poste      = $env:COMPUTERNAME
    Modele     = "$($pc.Manufacturer) $($pc.Model)"
    Windows    = "$($os.Caption) $($os.Version)"
    MemoireGo  = [math]::Round($pc.TotalPhysicalMemory / 1GB, 1)
    SecureBoot = try { Confirm-SecureBootUEFI } catch { $false }
} | ConvertTo-Json | Set-Content -Path (Join-Path $dossier 'inventaire.json') -Encoding UTF8
exit 0

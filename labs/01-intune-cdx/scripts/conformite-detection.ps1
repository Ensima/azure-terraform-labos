# Conformité personnalisée : renvoie une seule ligne JSON, évaluée par conformite-regles.json.
$disque = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$env:SystemDrive'"
$wu = Get-Service -Name wuauserv -ErrorAction SilentlyContinue
$resultat = @{
    EspaceLibreGo        = [int][math]::Floor($disque.FreeSpace / 1GB)
    WindowsUpdateActif   = [bool]($wu -and $wu.StartType -ne 'Disabled')
}
return $resultat | ConvertTo-Json -Compress

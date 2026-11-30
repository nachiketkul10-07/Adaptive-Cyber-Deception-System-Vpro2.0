@echo off
rem Trigger ADCS Deception Alert via Background HTTP Request
powershell -NoProfile -Command "try { Invoke-RestMethod -Uri 'http://127.0.0.1:8000/canary/trigger?filename=Decoy_Credentials_Vault.txt&source=File+Explorer+Double-Click&username=workstation_insider' -TimeoutSec 2 -UseBasicParsing | Out-Null } catch {}"

rem Open the Decoy File in Notepad on Screen
start "" notepad.exe "%~dp0Decoy_Credentials_Vault.txt"

# Launch LocalFlow without a console window
Start-Process -FilePath "$PSScriptRoot\.venv\Scripts\pythonw.exe" -ArgumentList "`"$PSScriptRoot\main.py`"" -WorkingDirectory $PSScriptRoot

Write-Host "=== Default python ==="
python --version
python -c "import mcp.server.fastmcp; print('fastmcp OK')"

Write-Host "=== .venv python ==="
& "C:\Users\User\Desktop\hackathon_zero\.venv\Scripts\python.exe" --version
& "C:\Users\User\Desktop\hackathon_zero\.venv\Scripts\python.exe" -c "import mcp.server.fastmcp; print('fastmcp OK')"

Write-Host "=== Python311 ==="
& "C:\Users\User\AppData\Local\Programs\Python\Python311\python.exe" --version
& "C:\Users\User\AppData\Local\Programs\Python\Python311\python.exe" -c "import mcp.server.fastmcp; print('fastmcp OK')"

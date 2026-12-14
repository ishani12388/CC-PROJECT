param(
    [string]$Name = "terminal",
    [string]$Output = "."
)

Add-Type -AssemblyName System.Drawing

Add-Type @"
using System;
using System.Runtime.InteropServices;
public class WinCapture {
    [DllImport("user32.dll")]
    public static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);
    [DllImport("user32.dll")]
    public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")]
    public static extern bool ShowWindowAsync(IntPtr hWnd, int nCmdShow);
    public struct RECT {
        public int Left, Top, Right, Bottom;
    }
}
"@

$terminal = Get-Process -Name WindowsTerminal -ErrorAction SilentlyContinue |
    Where-Object { $_.MainWindowHandle -ne 0 } |
    Select-Object -First 1

if (-not $terminal) {
    Write-Error "Windows Terminal window not found."
    exit 1
}

[WinCapture]::ShowWindowAsync($terminal.MainWindowHandle, 9) | Out-Null
[WinCapture]::SetForegroundWindow($terminal.MainWindowHandle) | Out-Null
Start-Sleep -Seconds 2

$rect = New-Object WinCapture+RECT
[WinCapture]::GetWindowRect($terminal.MainWindowHandle, [ref]$rect) | Out-Null

$width = $rect.Right - $rect.Left
$height = $rect.Bottom - $rect.Top

$bitmap = New-Object System.Drawing.Bitmap($width, $height)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$graphics.CopyFromScreen($rect.Left, $rect.Top, 0, 0, $bitmap.Size)

New-Item -ItemType Directory -Force -Path $Output | Out-Null
$file = Join-Path $Output "$Name.png"
$bitmap.Save($file, [System.Drawing.Imaging.ImageFormat]::Png)

$graphics.Dispose()
$bitmap.Dispose()

Write-Host "Saved terminal screenshot: $file"

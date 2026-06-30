# Safely terminate ONLY the Playwright test browser (and its helpers), never your
# personal Google Chrome. Playwright's Chromium lives under ...\ms-playwright\...,
# whereas your Chrome is under C:\Program Files\Google\Chrome — so we match by path.
#
# Usage:  powershell -ExecutionPolicy Bypass -File cleanup_test_browsers.ps1
#
# This leaves your open Chrome tabs untouched.

$killed = 0
Get-Process chrome, chromium -ErrorAction SilentlyContinue |
    Where-Object { $_.Path -and $_.Path -like '*ms-playwright*' } |
    ForEach-Object {
        try { Stop-Process -Id $_.Id -Force -ErrorAction Stop; $killed++ } catch {}
    }
Write-Host "Closed $killed Playwright test-browser process(es). Your personal Chrome was not touched."

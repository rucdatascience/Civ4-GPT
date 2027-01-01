param(
    [Parameter(Mandatory = $true)][string]$GameDirectory,
    [Parameter(Mandatory = $true)][string]$ModDirectory,
    [switch]$CompileOnly
)

$ErrorActionPreference = 'Stop'
if ([IntPtr]::Size -ne 4) {
    $x86PowerShell = Join-Path $env:WINDIR 'SysWOW64\WindowsPowerShell\v1.0\powershell.exe'
    $arguments = @('-NoProfile', '-NonInteractive', '-File', $PSCommandPath, '-GameDirectory', $GameDirectory, '-ModDirectory', $ModDirectory)
    if ($CompileOnly) {
        $arguments += '-CompileOnly'
    }
    & $x86PowerShell @arguments
    exit $LASTEXITCODE
}

$GameDirectory = (Resolve-Path -LiteralPath $GameDirectory).Path
$baseGame = Split-Path -Parent $GameDirectory
$env:PYTHONPATH = Join-Path $baseGame 'Assets\Python\System'
$env:CIVAI_VERIFY_PLUGIN = (Resolve-Path -LiteralPath (Join-Path $ModDirectory 'Assets\Python')).Path
$env:CIVAI_VERIFY_DIR = $PSScriptRoot
$sources = @(Get-ChildItem -LiteralPath $env:CIVAI_VERIFY_PLUGIN -Recurse -Filter '*.py')

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class CivPython {
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode)]
    public static extern bool SetDllDirectory(string path);
    [DllImport("python24.dll", CallingConvention=CallingConvention.Cdecl)]
    public static extern void Py_Initialize();
    [DllImport("python24.dll", CallingConvention=CallingConvention.Cdecl)]
    public static extern void Py_Finalize();
    [DllImport("python24.dll", CallingConvention=CallingConvention.Cdecl)]
    public static extern IntPtr Py_CompileString(byte[] code, string filename, int start);
    [DllImport("python24.dll", CallingConvention=CallingConvention.Cdecl)]
    public static extern int PyRun_SimpleString(string code);
    [DllImport("python24.dll", CallingConvention=CallingConvention.Cdecl)]
    public static extern void PyErr_Print();
}
'@

if (-not [CivPython]::SetDllDirectory($GameDirectory)) {
    throw "Cannot load the game's embedded Python DLL from $GameDirectory"
}

[CivPython]::Py_Initialize()
try {
    foreach ($source in $sources) {
        $code = [System.IO.File]::ReadAllText($source.FullName).Replace("`r`n", "`n")
        $bytes = [System.Text.Encoding]::UTF8.GetBytes($code) + [byte]0
        $compiled = [CivPython]::Py_CompileString($bytes, $source.Name, 257)
        if ($compiled -eq [IntPtr]::Zero) {
            [CivPython]::PyErr_Print()
            throw ('Python 2.4 could not compile ' + $source.FullName)
        }
        Write-Output ('Python 2.4 compiled ' + $source.Name)
    }
    if (-not $CompileOnly) {
        foreach ($test in 'verify-mailbox.py','verify-alliance.py','verify-group.py','verify-orbit.py','verify-tribute.py','verify-campaign.py','verify-trade-terms.py','verify-diplo-ui.py','verify-sovereignty.py','verify-politics.py','verify-research.py','verify-council.py','verify-notices.py','verify-journal.py','verify-chat.py','verify-orbit-ui.py') {
            $verification = "import os`nexecfile(os.path.join(os.environ['CIVAI_VERIFY_DIR'], '$test'), {'__name__':'__main__'})`n"
            if ([CivPython]::PyRun_SimpleString($verification) -ne 0) {
                throw "Python 2.4 verification failed in $test"
            }
        }
    }
} finally {
    [CivPython]::Py_Finalize()
    [void][CivPython]::SetDllDirectory($null)
}

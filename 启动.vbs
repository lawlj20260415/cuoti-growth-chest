' Cuoti Growth Chest - windowless launcher (fallback)
' Double-click to start: no console window, browser opens automatically.
Option Explicit

Dim fso, wsh, appPath, pyw
Set fso = CreateObject("Scripting.FileSystemObject")
Set wsh = CreateObject("WScript.Shell")

appPath = fso.GetParentFolderName(WScript.ScriptFullName) & "\app.py"

' If the service is already running, just open the browser.
If PortListening(8765) Then
    wsh.Run "http://127.0.0.1:8765/", 1, False
    WScript.Quit 0
End If

pyw = FindPythonw()
If pyw = "" Then
    MsgBox "No usable Python runtime found." & vbCrLf & vbCrLf & _
           "Install Python 3.10+ with Add Python to PATH, " & vbCrLf & _
           "or keep the bundled runtime folder.", 16, "Cuoti Growth Chest - Launch Failed"
    WScript.Quit 1
End If

' 0 = hidden window; False = do not wait
Dim cmd
cmd = """" & pyw & """ """ & appPath & """"
wsh.Run cmd, 0, False

' Wait for the service to become ready (about 10 seconds).
Dim i
For i = 1 To 50
    WScript.Sleep 200
    If PortListening(8765) Then Exit For
Next

If PortListening(8765) Then
    wsh.Run "http://127.0.0.1:8765/", 1, False
Else
    MsgBox "Service did not start." & vbCrLf & vbCrLf & _
           "Run start.bat --check to inspect the runtime, and check whether port 8765 is in use.", _
           16, "Cuoti Growth Chest - Launch Failed"
End If

' ---------- functions ----------

Function FindPythonw()
    Dim subf, p, tmp, f, line
    FindPythonw = ""

    ' 0) Prefer the bundled runtime (works after moving to another PC).
    Dim bundled
    bundled = fso.GetParentFolderName(WScript.ScriptFullName) & "\runtime\pythonw.exe"
    If fso.FileExists(bundled) Then
        FindPythonw = bundled
        Exit Function
    End If

    ' 1) WorkBuddy bundled Python (versions\*\pythonw.exe)
    Dim verFolder
    verFolder = wsh.ExpandEnvironmentStrings("%USERPROFILE%\.workbuddy\binaries\python\versions")
    If fso.FolderExists(verFolder) Then
        For Each subf In fso.GetFolder(verFolder).SubFolders
            p = subf.Path & "\pythonw.exe"
            If fso.FileExists(p) Then
                FindPythonw = p
                Exit Function
            End If
        Next
    End If

    ' 2) pythonw.exe on PATH (skip Microsoft Store placeholder)
    tmp = wsh.ExpandEnvironmentStrings("%TEMP%\cuoti_where_pyw.txt")
    wsh.Run "cmd /c where pythonw > """ & tmp & """ 2>nul", 0, True
    If fso.FileExists(tmp) Then
        Set f = fso.OpenTextFile(tmp, 1, True)
        Do While Not f.AtEndOfStream
            line = Trim(f.ReadLine())
            If line <> "" Then
                If InStr(1, line, "WindowsApps", vbTextCompare) = 0 Then
                    If fso.FileExists(line) Then
                        FindPythonw = line
                        Exit Do
                    End If
                End If
            End If
        Loop
        f.Close()
    End If
End Function

Function PortListening(port)
    Dim tmp, f, txt, line, parts, pid
    PortListening = False
    tmp = wsh.ExpandEnvironmentStrings("%TEMP%\cuoti_netstat.txt")
    wsh.Run "cmd /c netstat -ano > """ & tmp & """ 2>nul", 0, True
    If Not fso.FileExists(tmp) Then Exit Function
    Set f = fso.OpenTextFile(tmp, 1, True)
    Do While Not f.AtEndOfStream
        line = f.ReadLine()
        If InStr(line, ":" & port & " ") > 0 And InStr(line, "LISTENING") > 0 Then
            parts = Split(line)
            If UBound(parts) >= 4 Then
                pid = Trim(parts(UBound(parts)))
                If IsNumeric(pid) And CLng(pid) > 0 Then
                    PortListening = True
                    Exit Do
                End If
            End If
        End If
    Loop
    f.Close()
End Function

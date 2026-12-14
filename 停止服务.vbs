' Cuoti Growth Chest - stop service (windowless)
Option Explicit
Dim fso, wsh, tmp, f, line, parts, pid, killed
Set fso = CreateObject("Scripting.FileSystemObject")
Set wsh = CreateObject("WScript.Shell")
killed = 0

tmp = wsh.ExpandEnvironmentStrings("%TEMP%\cuoti_netstat_stop.txt")
wsh.Run "cmd /c netstat -ano > """ & tmp & """ 2>nul", 0, True
If Not fso.FileExists(tmp) Then
    MsgBox "Could not check the port status.", 48, "Cuoti Growth Chest"
    WScript.Quit
End If

Set f = fso.OpenTextFile(tmp, 1, True)
Dim seen
Set seen = CreateObject("Scripting.Dictionary")
Do While Not f.AtEndOfStream
    line = f.ReadLine()
    If InStr(line, ":8765 ") > 0 And InStr(line, "LISTENING") > 0 Then
        parts = Split(line)
        pid = Trim(parts(UBound(parts)))
        If IsNumeric(pid) And CLng(pid) > 0 Then
            If Not seen.Exists(pid) Then
                seen.Add pid, True
                wsh.Run "cmd /c taskkill /PID " & pid & " /F >nul 2>nul", 0, True
                killed = killed + 1
            End If
        End If
    End If
Loop
f.Close()

If killed > 0 Then
    MsgBox "Service stopped (ended " & killed & " process(es)).", 64, "Cuoti Growth Chest"
Else
    MsgBox "No running service found.", 64, "Cuoti Growth Chest"
End If

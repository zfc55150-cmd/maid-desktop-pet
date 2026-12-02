Option Explicit
Dim shell, fso, root, psExe, command, exitCode
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
psExe = shell.ExpandEnvironmentStrings("%WINDIR%") & "\System32\WindowsPowerShell\v1.0\powershell.exe"
command = Chr(34) & psExe & Chr(34) & " -NoLogo -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File " & Chr(34) & root & "\portable\stop.ps1" & Chr(34) & " -Root " & Chr(34) & root & Chr(34)
exitCode = shell.Run(command, 0, True)
If exitCode <> 0 Then
  MsgBox "DeepSeek-Niang could not stop safely." & vbCrLf & "Code: " & exitCode, vbCritical, "DeepSeek-Niang"
  WScript.Quit exitCode
End If

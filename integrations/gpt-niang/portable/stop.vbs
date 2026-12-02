Option Explicit
Dim shell, fso, portableDir, root, psExe, stopCmd, stopCode
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
portableDir = fso.GetParentFolderName(WScript.ScriptFullName)
root = fso.GetParentFolderName(portableDir)
psExe = shell.ExpandEnvironmentStrings("%WINDIR%") & "\System32\WindowsPowerShell\v1.0\powershell.exe"
stopCmd = Chr(34) & psExe & Chr(34) & " -NoLogo -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File " & Chr(34) & root & "\portable\stop.ps1" & Chr(34) & " -Root " & Chr(34) & root & Chr(34)
stopCode = shell.Run(stopCmd, 0, True)
If stopCode <> 0 Then
  MsgBox "GPT-Niang could not stop safely." & vbCrLf & "Code: " & stopCode, vbCritical, "GPT-Niang"
  WScript.Quit stopCode
End If

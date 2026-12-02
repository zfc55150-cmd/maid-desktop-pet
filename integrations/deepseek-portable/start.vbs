Option Explicit
Dim shell, fso, root, command, exitCode, scCmd
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = root
If fso.FileExists(root & "\portable\create-shortcuts.vbs") Then
  scCmd = Chr(34) & shell.ExpandEnvironmentStrings("%WINDIR%") & "\System32\wscript.exe" & Chr(34) & " " & Chr(34) & root & "\portable\create-shortcuts.vbs" & Chr(34)
  shell.Run scCmd, 0, False
End If
command = Chr(34) & root & "\node.exe" & Chr(34) & " " & Chr(34) & root & "\launcher.mjs" & Chr(34)
exitCode = shell.Run(command, 0, True)
If exitCode <> 0 Then
  MsgBox "DeepSeek-Niang failed to start. Check launcher.log in state folder for details." & vbCrLf & "Code: " & exitCode, vbCritical, "DeepSeek-Niang"
  WScript.Quit exitCode
End If

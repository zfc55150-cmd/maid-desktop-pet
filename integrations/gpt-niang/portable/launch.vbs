Option Explicit
Dim shell, fso, portableDir, root, bootCmd, bootCode, appCmd, scCmd
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
portableDir = fso.GetParentFolderName(WScript.ScriptFullName)
root = fso.GetParentFolderName(portableDir)
shell.CurrentDirectory = root
bootCmd = Chr(34) & root & "\node\node.exe" & Chr(34) & " " & Chr(34) & root & "\portable\bootstrap.cjs" & Chr(34) & " " & Chr(34) & root & Chr(34)
bootCode = shell.Run(bootCmd, 0, True)
If bootCode <> 0 Then
  MsgBox "GPT-Niang failed to initialize. Make sure the ZIP was fully extracted, then retry." & vbCrLf & "Code: " & bootCode, vbCritical, "GPT-Niang"
  WScript.Quit bootCode
End If
If fso.FileExists(root & "\portable\create-shortcuts.vbs") Then
  scCmd = Chr(34) & shell.ExpandEnvironmentStrings("%WINDIR%") & "\System32\wscript.exe" & Chr(34) & " " & Chr(34) & root & "\portable\create-shortcuts.vbs" & Chr(34)
  shell.Run scCmd, 0, False
End If
appCmd = Chr(34) & root & "\electron\electron.exe" & Chr(34) & " " & Chr(34) & root & "\app\main.cjs" & Chr(34) & " " & Chr(34) & root & Chr(34)
shell.Run appCmd, 0, False

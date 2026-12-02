Option Explicit
Dim shell, fso, portableDir, root, wscriptExe, makeDesktop, i, arg
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
portableDir = fso.GetParentFolderName(WScript.ScriptFullName)
root = fso.GetParentFolderName(portableDir)
wscriptExe = shell.ExpandEnvironmentStrings("%WINDIR%") & "\System32\wscript.exe"
makeDesktop = False
For i = 0 To WScript.Arguments.Count - 1
  arg = LCase(WScript.Arguments(i))
  If arg = "/desktop" Or arg = "--desktop" Then makeDesktop = True
Next

Sub WriteShortcut(lnkPath, vbsPath, icoPath, desc)
  Dim sc
  Set sc = shell.CreateShortcut(lnkPath)
  sc.TargetPath = wscriptExe
  sc.Arguments = Chr(34) & vbsPath & Chr(34)
  sc.WorkingDirectory = root
  If fso.FileExists(icoPath) Then
    sc.IconLocation = icoPath & ",0"
  End If
  sc.Description = desc
  sc.WindowStyle = 1
  sc.Save
End Sub

Dim startLnk, stopLnk, deskLnk, startVbs, stopVbs, startIco, stopIco, desktopDir
startLnk = root & "\" & ChrW(&H542F) & ChrW(&H52A8) & " GPT" & ChrW(&H5A18) & ".lnk"
stopLnk = root & "\" & ChrW(&H505C) & ChrW(&H6B62) & " GPT" & ChrW(&H5A18) & ".lnk"
startVbs = root & "\portable\launch.vbs"
stopVbs = root & "\portable\stop.vbs"
startIco = root & "\icons\gpt-start.ico"
stopIco = root & "\icons\gpt-stop.ico"

WriteShortcut startLnk, startVbs, startIco, "Start GPT-Niang Desktop Pet"
WriteShortcut stopLnk, stopVbs, stopIco, "Stop GPT-Niang Desktop Pet"

If makeDesktop Then
  desktopDir = shell.SpecialFolders("Desktop")
  deskLnk = desktopDir & "\GPT" & ChrW(&H5A18) & ".lnk"
  WriteShortcut deskLnk, startVbs, startIco, "GPT-Niang Desktop Pet"
  MsgBox "Desktop shortcut created: " & deskLnk, vbInformation, "GPT-Niang"
End If

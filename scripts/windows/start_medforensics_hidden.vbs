Option Explicit

Dim shell, fileSystem, scriptDirectory, launcher, command
Set shell = CreateObject("WScript.Shell")
Set fileSystem = CreateObject("Scripting.FileSystemObject")

scriptDirectory = fileSystem.GetParentFolderName(WScript.ScriptFullName)
launcher = fileSystem.BuildPath(scriptDirectory, "start_medforensics_demo.cmd")

If Not fileSystem.FileExists(launcher) Then
    WScript.Quit 2
End If

command = """" & shell.ExpandEnvironmentStrings("%ComSpec%") & """ /D /C """ & launcher & """"
shell.Run command, 0, False

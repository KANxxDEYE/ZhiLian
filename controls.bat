@echo off
cd /d "%~dp0"
set "fx=%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319"
"%fx%\csc.exe" /nologo /target:exe /out:ControlReader.exe /r:"%fx%\WPF\UIAutomationClient.dll" /r:"%fx%\WPF\UIAutomationTypes.dll" /r:"%fx%\WPF\WindowsBase.dll" /r:System.Web.Extensions.dll ControlReader.cs

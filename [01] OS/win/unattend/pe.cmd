@echo off
setlocal EnableExtensions DisableDelayedExpansion
if /i "%~1"=="/console" goto :console
start "Windows Setup - Disk chooser" /wait cmd.exe /d /c X:\pe.cmd /console
rem Cancellation or failure should end the PE session.
if not errorlevel 1 exit /b 0
wpeutil.exe shutdown
exit /b 1

:console
wpeutil.exe SetKeyboardLayout 0409:00000409
wpeutil.exe UpdateBootInfo || goto :firmware_error
set "FIRMWARE="
for /f "tokens=3" %%t in ('reg.exe query HKLM\System\CurrentControlSet\Control /v PEFirmwareType 2^>nul') do set "FIRMWARE=%%t"
if not "%FIRMWARE%"=="0x2" goto :firmware_error

call :print "Checking installation media"
set "IMAGE_FILE="
set "SWM_PARAM="
set "XML_FILE="
set "PEDRIVERS_FOLDER="
for %%d in (C D E F G H I J K L M N O P Q R S T U V W X Y Z) do call :find_image %%d:
if not defined IMAGE_FILE goto :image_error
for /f "tokens=2,*" %%a in ('reg.exe query HKLM\System\Setup /v UnattendFile 2^>nul') do if exist "%%b" set "XML_FILE=%%b"
if not defined XML_FILE (
    for %%d in (C D E F G H I J K L M N O P Q R S T U V W X Y Z) do call :find_answer %%d:
)
if not defined XML_FILE call :fail "Could not locate the active autounattend.xml."
if not exist "%XML_FILE%" call :fail "The answer file is inaccessible."
for %%d in (C D E F G H I J K L M N O P Q R S T U V W X Y Z) do call :find_drivers %%d:
if defined PEDRIVERS_FOLDER (
    call :print "Loading storage drivers from $WinPEDriver$"
    for /r "%PEDRIVERS_FOLDER%" %%f in (*.inf) do drvload.exe "%%f"
)

rem For a custom edition, set IMAGE_NAME to the exact DISM image name here.
set "IMAGE_NAME="
dism.exe /English /Get-ImageInfo /ImageFile:"%IMAGE_FILE%" >X:\sysopt-image.log 2>&1 || goto :image_error
if defined IMAGE_NAME goto :check_image_override
for %%i in ("Windows 10 Pro" "Windows 11 Pro") do call :detect_pro "%%~i"
if not defined IMAGE_NAME goto :image_error
goto :image_ready
:check_image_override
call :has_image "%IMAGE_NAME%"
if errorlevel 1 goto :image_error

:image_ready
echo Image: "%IMAGE_NAME%" [%IMAGE_FILE%]
echo Answer file: "%XML_FILE%"
rem Keep the chooser in this script so Ventoy only needs the answer file and ISO.
> X:\sysopt-disk-chooser.vbs (
    for /f "tokens=1,*" %%a in (X:\pe.cmd) do if "%%a"=="::VBS" echo:%%b
)
if exist X:\sysopt-layout.ok del /q X:\sysopt-layout.ok
if exist X:\sysopt-layout.ok goto :chooser_error
cscript.exe //nologo X:\sysopt-disk-chooser.vbs "%IMAGE_FILE%" "%XML_FILE%" "%PEDRIVERS_FOLDER%"
if errorlevel 3 goto :chooser_error
if errorlevel 2 exit /b 2
if errorlevel 1 goto :chooser_error
if not exist X:\sysopt-layout.ok goto :chooser_error

call :print "Applying Windows image to target disk"
dism.exe /Apply-Image /ImageFile:"%IMAGE_FILE%" %SWM_PARAM% /Name:"%IMAGE_NAME%" /ApplyDir:W:\ /CheckIntegrity /Verify || call :fail "DISM could not apply Windows."

call :print "Writing UEFI boot files to the selected disk"
bcdboot.exe W:\Windows /s S: /f UEFI || call :fail "BCDBoot could not configure the EFI partition."
if not exist S:\EFI\Boot\bootx64.efi (
    if not exist S:\EFI\Boot\ mkdir S:\EFI\Boot
    copy /y S:\EFI\Microsoft\Boot\bootmgfw.efi S:\EFI\Boot\bootx64.efi >nul || call :fail "Could not write the UEFI fallback boot file."
)

call :print "Copying answer file to target disk"
if not exist W:\Windows\Panther\ mkdir W:\Windows\Panther
copy /y "%XML_FILE%" W:\Windows\Panther\unattend.xml >nul || call :fail "Could not copy the answer file."

if defined PEDRIVERS_FOLDER (
    call :print "Adding drivers from $WinPEDriver$ folder to new installation"
    dism.exe /Add-Driver /Image:W:\ /Driver:"%PEDRIVERS_FOLDER%" /Recurse || call :fail "Could not stage drivers in Windows."
)

call :print "Disabling 8.3 file names"
fsutil.exe 8dot3name set W: 1
fsutil.exe 8dot3name strip /s /f W:\
reg.exe LOAD HKLM\mount W:\Windows\System32\config\SYSTEM
reg.exe ADD HKLM\mount\ControlSet001\Control\FileSystem /v NtfsDisable8dot3NameCreation /t REG_DWORD /d 1 /f
reg.exe UNLOAD HKLM\mount

call :print "Setting device setup region to India (GeoID 113)"
reg.exe LOAD HKLM\mount W:\Windows\System32\config\SOFTWARE
reg.exe ADD "HKLM\mount\Microsoft\Windows\CurrentVersion\Control Panel\DeviceRegion" /v DeviceRegion /t REG_DWORD /d 113 /f
reg.exe UNLOAD HKLM\mount

call :print "Restarting. Boot the selected disk if the firmware returns to USB."
wpeutil.exe reboot || call :fail "WinPE could not restart."
exit /b 0

:find_image
set "CANDIDATE="
if exist %1\sources\install.swm set "CANDIDATE=%1\sources\install.swm"
if exist %1\sources\install.esd set "CANDIDATE=%1\sources\install.esd"
if exist %1\sources\install.wim set "CANDIDATE=%1\sources\install.wim"
if not defined CANDIDATE exit /b 0
if defined IMAGE_FILE call :fail "Multiple install image drives found. Disconnect the extra installation media and reboot."
set "IMAGE_FILE=%CANDIDATE%"
if /i "%CANDIDATE:~-4%"==".swm" set "SWM_PARAM=/SWMFile:%1\sources\install*.swm"
exit /b 0

:find_answer
if not exist %1\autounattend.xml exit /b 0
if defined XML_FILE call :fail "Multiple root answer files found. Leave only the intended installation media connected."
set "XML_FILE=%1\autounattend.xml"
exit /b 0

:find_drivers
if not exist %1\$WinPEDriver$\ exit /b 0
if defined PEDRIVERS_FOLDER call :fail "Multiple $WinPEDriver$ folders found. Leave only the intended driver source connected."
set "PEDRIVERS_FOLDER=%1\$WinPEDriver$"
exit /b 0

:detect_pro
call :has_image "%~1"
if errorlevel 1 exit /b 0
if defined IMAGE_NAME (
    type X:\sysopt-image.log
    call :fail "The ISO lists both Windows 10 Pro and Windows 11 Pro. Set IMAGE_NAME to one of those names."
)
set "IMAGE_NAME=%~1"
exit /b 0

:has_image
for /f "tokens=1,2*" %%a in (X:\sysopt-image.log) do (
    if /i "%%a"=="Name" if "%%b"==":" if /i "%%c"=="%~1" exit /b 0
)
exit /b 1

:image_error
if exist X:\sysopt-image.log type X:\sysopt-image.log
call :fail "Could not verify the install image. Check the DISM output and set IMAGE_NAME for a custom edition."

:chooser_error
call :fail "Disk chooser failed. Check the error above and verify WinPE includes WMI and Scripting."

:firmware_error
call :fail "Boot this installer in UEFI mode. Legacy BIOS and CSM are unsupported by this layout."

:fail
call :print "Fatal error: %~1"
pause
exit 1

:print
echo:
echo:*** %~1 ***
echo:
exit /b 0

::VBS Option Explicit
::VBS Const MiB = 1048576, GiB = 1073741824
::VBS Const AlignmentMiB = 4, MinGiB = 32
::VBS Const LayoutPath = "X:\sysopt-layout.txt"
::VBS Dim wmi, fso, shell, digits, protectedDisks, choices, disk, key, answer, reason
::VBS Dim wanted, maxSize, efiMiB, identity, fresh, layout, attempt
::VBS Set wmi = GetObject("winmgmts:\\.\root\cimv2")
::VBS Set fso = CreateObject("Scripting.FileSystemObject")
::VBS Set shell = CreateObject("WScript.Shell")
::VBS Set digits = New RegExp
::VBS ' Keep CLng inside its range, even for accidentally pasted input.
::VBS digits.Pattern = "^[0-9]{1,9}$"
::VBS CheckLetters
::VBS Do
::VBS     Set protectedDisks = FindProtectedDisks()
::VBS     Set choices = CreateObject("Scripting.Dictionary")
::VBS     WScript.Echo vbCrLf & "========== Windows Setup | Choose a disk =========="
::VBS     For Each disk In wmi.InstancesOf("Win32_DiskDrive")
::VBS         key = CStr(disk.Index)
::VBS         reason = Exclusion(disk, protectedDisks)
::VBS         If reason = "" Then
::VBS             choices.Add key, disk
::VBS             reason = "max custom C: " & MaxGiB(disk) & " GiB"
::VBS         Else
::VBS             reason = "unavailable: " & reason
::VBS         End If
::VBS         WScript.Echo "Disk " & key & "  " & DiskDescription(disk) & "  [" & reason & "]"
::VBS     Next
::VBS     If choices.Count = 0 Then Fail "No eligible disks. Check connections or load the WinPE storage driver."
::VBS     Do
::VBS         answer = Prompt("Disk number [R=rescan, Q=cancel]: ")
::VBS         If answer = "R" Then Exit Do
::VBS         If digits.Test(answer) Then
::VBS             key = CStr(CLng(answer))
::VBS             If choices.Exists(key) Then Exit Do
::VBS         End If
::VBS         WScript.Echo "Enter the number of an available disk."
::VBS     Loop
::VBS     If answer <> "R" Then
::VBS         Set disk = choices(key)
::VBS         identity = Fingerprint(disk)
::VBS         maxSize = MaxGiB(disk)
::VBS         efiMiB = EfiSizeMiB(disk)
::VBS         WScript.Echo "Selected disk " & key & "  " & DiskDescription(disk)
::VBS         Do
::VBS             answer = Prompt("C: size [Enter=use remaining space, " & MinGiB & "-" & maxSize & " GiB, B=back, Q=cancel]: ")
::VBS             If answer = "B" Then Exit Do
::VBS             If answer = "" Then
::VBS                 wanted = 0
::VBS                 Exit Do
::VBS             End If
::VBS             If digits.Test(answer) Then
::VBS                 wanted = CLng(answer)
::VBS                 If wanted >= MinGiB And wanted <= maxSize Then Exit Do
::VBS             End If
::VBS             WScript.Echo "Press Enter for all remaining space, or enter a whole number from " & MinGiB & " to " & maxSize & "."
::VBS         Loop
::VBS         If answer <> "B" Then
::VBS             WScript.Echo vbCrLf & "ALL partitions and data on disk " & key & " will be erased."
::VBS             WScript.Echo DiskDescription(disk)
::VBS             If wanted = 0 Then
::VBS                 WScript.Echo "Layout: " & efiMiB & " MiB EFI + Windows using the remaining space."
::VBS             Else
::VBS                 WScript.Echo "Layout: " & efiMiB & " MiB EFI + " & wanted & " GiB Windows (+" & BufferMiB(wanted) & " MiB). Remaining space stays unallocated."
::VBS             End If
::VBS             If Prompt("Type WIPE " & key & " to install [anything else=back, Q=cancel]: ") = "WIPE " & key Then Exit Do
::VBS             WScript.Echo "Confirmation did not match. No disk changes were made."
::VBS         End If
::VBS     End If
::VBS Loop
::VBS ' Re-read the disk number and media mappings just before it becomes destructive.
::VBS CheckLetters
::VBS Set protectedDisks = FindProtectedDisks()
::VBS Set fresh = Nothing
::VBS For Each disk In wmi.ExecQuery("SELECT * FROM Win32_DiskDrive WHERE Index=" & key)
::VBS     Set fresh = disk
::VBS Next
::VBS If fresh Is Nothing Then Fail "The selected disk disappeared. Reboot and start again."
::VBS If Fingerprint(fresh) <> identity Then Fail "Disk identity changed. Reboot and start again."
::VBS If Exclusion(fresh, protectedDisks) <> "" Then Fail "The selected disk is no longer eligible."
::VBS If wanted > MaxGiB(fresh) Then Fail "The selected disk no longer has enough capacity."
::VBS Set layout = fso.CreateTextFile(LayoutPath, True)
::VBS layout.WriteLine "SELECT DISK=" & key
::VBS layout.WriteLine "CLEAN"
::VBS layout.WriteLine "CONVERT GPT"
::VBS layout.WriteLine "CREATE PARTITION EFI SIZE=" & efiMiB
::VBS layout.WriteLine "FORMAT QUICK FS=FAT32 LABEL=System"
::VBS layout.WriteLine "ASSIGN LETTER=S"
::VBS If wanted = 0 Then
::VBS     layout.WriteLine "CREATE PARTITION PRIMARY"
::VBS Else
::VBS     layout.WriteLine "CREATE PARTITION PRIMARY SIZE=" & (CDbl(wanted) * 1024 + BufferMiB(wanted))
::VBS End If
::VBS layout.WriteLine "FORMAT QUICK FS=NTFS LABEL=Windows UNIT=8192"
::VBS layout.WriteLine "ASSIGN LETTER=W"
::VBS layout.Close
::VBS WScript.Echo vbCrLf & "Wiping and formatting disk " & key
::VBS If shell.Run("diskpart.exe /s " & LayoutPath, 1, True) <> 0 Then Fail "DiskPart could not finish. Check its output before retrying."
::VBS For attempt = 1 To 20
::VBS     If CheckVolumes(key, wanted, efiMiB) Then
::VBS         Set layout = fso.CreateTextFile("X:\sysopt-layout.ok", False)
::VBS         layout.Close
::VBS         WScript.Quit 0
::VBS     End If
::VBS     WScript.Sleep 500
::VBS Next
::VBS Fail "Could not verify the selected disk's FAT32 and NTFS volumes or the requested Windows capacity."
::VBS Sub Fail(message)
::VBS     WScript.Echo message
::VBS     WScript.Quit 1
::VBS End Sub
::VBS Function Prompt(message)
::VBS     Dim value, readError
::VBS     WScript.StdOut.Write message
::VBS     On Error Resume Next
::VBS     value = WScript.StdIn.ReadLine
::VBS     readError = Err.Number
::VBS     On Error GoTo 0
::VBS     If readError <> 0 Or UCase(Trim(value)) = "Q" Then
::VBS         WScript.Echo "Installation cancelled. No disk changes were made."
::VBS         WScript.Quit 2
::VBS     End If
::VBS     Prompt = UCase(Trim(value))
::VBS End Function
::VBS Function DiskDescription(drive)
::VBS     Dim size, serial
::VBS     size = "unknown capacity"
::VBS     If Not IsNull(drive.Size) Then size = FormatNumber(CDbl(drive.Size) / GiB, 1, -1, 0, 0) & " GiB"
::VBS     serial = Trim(drive.SerialNumber & "")
::VBS     If serial <> "" Then serial = "  S/N " & serial
::VBS     DiskDescription = Trim(drive.Model & "") & "  " & size & "  partitions: " & drive.Partitions & serial
::VBS End Function
::VBS Function Exclusion(drive, media)
::VBS     Dim bus, pnp
::VBS     bus = UCase(drive.InterfaceType & "")
::VBS     pnp = UCase(drive.PNPDeviceID & "")
::VBS     Exclusion = ""
::VBS     If media.Exists(CStr(drive.Index)) Then
::VBS         Exclusion = "installation media " & media(CStr(drive.Index))
::VBS     ElseIf bus = "USB" Or Left(pnp, 3) = "USB" Or InStr(1, drive.MediaType & "", "Removable", 1) > 0 Then
::VBS         Exclusion = "USB or removable media"
::VBS     ElseIf pnp = "" Or IsNull(drive.Size) Then
::VBS         Exclusion = "missing disk identity or capacity"
::VBS     ElseIf MaxGiB(drive) < MinGiB Then
::VBS         Exclusion = "too small for " & MinGiB & " GiB of Windows space"
::VBS     End If
::VBS End Function
::VBS Function Fingerprint(drive)
::VBS     Fingerprint = drive.PNPDeviceID & "|" & drive.SerialNumber & "|" & drive.Model & "|" & drive.Size & "|" & drive.BytesPerSector
::VBS End Function
::VBS Function EfiSizeMiB(drive)
::VBS     ' Keep the 300 MiB layout for native 4K sectors and unknown geometry.
::VBS     EfiSizeMiB = 300
::VBS     If drive.BytesPerSector = 512 Then EfiSizeMiB = 200
::VBS End Function
::VBS Function BufferMiB(size)
::VBS     ' Around 100-999 GB Explorer uses whole GB. Below 100 it can show a decimal.
::VBS     BufferMiB = 250
::VBS     If size < 100 Then BufferMiB = 32
::VBS End Function
::VBS Function MaxGiB(drive)
::VBS     Dim available, candidate
::VBS     available = Fix(CDbl(drive.Size) / MiB) - EfiSizeMiB(drive) - AlignmentMiB
::VBS     candidate = Int(available / 1024)
::VBS     If candidate * 1024 + BufferMiB(candidate) > available Then candidate = candidate - 1
::VBS     MaxGiB = candidate
::VBS End Function
::VBS Sub CheckLetters
::VBS     If fso.DriveExists("S:") Or fso.DriveExists("W:") Then
::VBS         Fail "WinPE drive letters S: and W: must be free. Disconnect the device using them or free those letters in WinPE."
::VBS     End If
::VBS End Sub
::VBS Function Partitions(letter)
::VBS     Set Partitions = wmi.ExecQuery("ASSOCIATORS OF {Win32_LogicalDisk.DeviceID=" & Chr(34) & letter & Chr(34) & "} " & _
::VBS         "WHERE AssocClass=Win32_LogicalDiskToPartition ResultClass=Win32_DiskPartition")
::VBS End Function
::VBS Function FindProtectedDisks()
::VBS     Dim media, source, drive, path, letter, ventoyDrive, ramAnswer
::VBS     Set media = CreateObject("Scripting.Dictionary")
::VBS     If Not fso.FileExists(WScript.Arguments(0)) Or Not fso.FileExists(WScript.Arguments(1)) Then
::VBS         Fail "The install image or answer file disappeared. Reconnect the media and reboot."
::VBS     End If
::VBS     ventoyDrive = ""
::VBS     ramAnswer = ""
::VBS     ReadVentoyMedia media, ventoyDrive, ramAnswer
::VBS     For Each source In WScript.Arguments
::VBS         If source <> "" Then
::VBS             letter = UCase(fso.GetDriveName(source))
::VBS             ProtectDrive media, letter, letter = ventoyDrive Or StrComp(source, ramAnswer, vbTextCompare) = 0
::VBS         End If
::VBS     Next
::VBS     ' Ventoy can mount the ISO as optical media while its files live on another disk.
::VBS     For Each drive In fso.Drives
::VBS         If drive.DriveType = 1 Or drive.DriveType = 2 Then
::VBS             If drive.IsReady And UCase(drive.DriveLetter) <> "X" Then
::VBS                 path = drive.Path & "\"
::VBS                 letter = UCase(drive.Path)
::VBS                 If fso.FileExists(path & "ventoy\ventoy.json") Or fso.FileExists(path & "autounattend.xml") Then
::VBS                     ProtectDrive media, letter, letter = ventoyDrive
::VBS                 ElseIf UCase(drive.VolumeName) = "VTOYEFI" Or UCase(drive.VolumeName) = "VENTOY" Then
::VBS                     ProtectDrive media, letter, letter = ventoyDrive
::VBS                 End If
::VBS             End If
::VBS         End If
::VBS     Next
::VBS     Set FindProtectedDisks = media
::VBS End Function
::VBS Sub ReadVentoyMedia(media, bootDrive, ramAnswer)
::VBS     Dim logPath, logFile, logText, boot, iso, moved, isoDrive
::VBS     logPath = "X:\Windows\System32\ventoy.log"
::VBS     If Not fso.FileExists(logPath) Then Exit Sub
::VBS     Set logFile = fso.OpenTextFile(logPath)
::VBS     logText = logFile.ReadAll
::VBS     logFile.Close
::VBS     ' Ventoy validates its physical disk before mounting the ISO or copying Unattend.xml to ImDisk.
::VBS     Set boot = LastVentoyMatch(logText, "Disk check OK ([A-Z]:) ([0-9]{1,9})\r?$")
::VBS     If boot Is Nothing Then Exit Sub
::VBS     bootDrive = UCase(boot.SubMatches(0))
::VBS     media(CStr(CLng(boot.SubMatches(1)))) = "Ventoy " & bootDrive
::VBS     Set iso = LastVentoyMatch(logText, "Find ISO file <([A-Z]:)\\[^>\r\n]+>\r?$")
::VBS     If iso Is Nothing Then Exit Sub
::VBS     isoDrive = UCase(iso.SubMatches(0))
::VBS     ' A Ventoy link can point to an ISO on a second physical disk.
::VBS     If isoDrive <> bootDrive Then ProtectDrive media, isoDrive, False
::VBS     Set moved = LastVentoyMatch(logText, "Move file <[^>]+> ==> <([A-Z]:\\Unattend\.xml)>, use the later as unattend XML\r?$")
::VBS     If Not moved Is Nothing Then ramAnswer = moved.SubMatches(0)
::VBS End Sub
::VBS Function LastVentoyMatch(logText, pattern)
::VBS     Dim regex, matches
::VBS     Set regex = New RegExp
::VBS     regex.Pattern = pattern
::VBS     regex.IgnoreCase = True
::VBS     regex.MultiLine = True
::VBS     regex.Global = True
::VBS     Set matches = regex.Execute(logText)
::VBS     Set LastVentoyMatch = Nothing
::VBS     If matches.Count > 0 Then Set LastVentoyMatch = matches.Item(matches.Count - 1)
::VBS End Function
::VBS Sub ProtectDrive(media, letter, allowUnmapped)
::VBS     Dim volume, part, found
::VBS     If UCase(letter) = "X:" Then Exit Sub
::VBS     If Not fso.DriveExists(letter) Then Fail "An installation source is inaccessible: " & letter
::VBS     Set volume = fso.GetDrive(letter)
::VBS     If volume.DriveType = 4 Or volume.DriveType = 5 Then Exit Sub  ' Optical or RAM disk.
::VBS     found = False
::VBS     For Each part In Partitions(letter)
::VBS         media(CStr(part.DiskIndex)) = letter
::VBS         found = True
::VBS     Next
::VBS     If Not found And Not allowUnmapped Then Fail "Could not identify the physical disk behind installation source " & letter
::VBS End Sub
::VBS Function CheckVolumes(key, size, efiMiB)
::VBS     Dim windows, efi, part, expectedBytes, onTarget, efiOnTarget
::VBS     CheckVolumes = False
::VBS     If Not fso.DriveExists("W:") Or Not fso.DriveExists("S:") Then Exit Function
::VBS     Set windows = fso.GetDrive("W:")
::VBS     Set efi = fso.GetDrive("S:")
::VBS     If Not windows.IsReady Or Not efi.IsReady Then Exit Function
::VBS     If windows.FileSystem <> "NTFS" Or efi.FileSystem <> "FAT32" Then Exit Function
::VBS     If size > 0 Then expectedBytes = (CDbl(size) * 1024 + BufferMiB(size)) * MiB
::VBS     onTarget = False
::VBS     For Each part In Partitions("W:")
::VBS         If CStr(part.DiskIndex) <> key Then Exit Function
::VBS         If size > 0 Then
::VBS             If CDbl(part.Size) <> expectedBytes Then Exit Function
::VBS         End If
::VBS         onTarget = True
::VBS     Next
::VBS     efiOnTarget = False
::VBS     For Each part In Partitions("S:")
::VBS         If CStr(part.DiskIndex) <> key Or CDbl(part.Size) <> efiMiB * MiB Then Exit Function
::VBS         efiOnTarget = True
::VBS     Next
::VBS     If size = 0 Then size = MinGiB
::VBS     CheckVolumes = onTarget And efiOnTarget And CDbl(windows.TotalSize) >= CDbl(size) * GiB
::VBS End Function

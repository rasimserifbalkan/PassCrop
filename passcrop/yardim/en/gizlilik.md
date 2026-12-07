# Privacy

## Is my photo sent anywhere?

No. The photo is processed only on this computer, in memory. The program sends no usage data, crash reports or
statistics; it has no advertising or analytics component.

The free edition never connects to the internet. The "Frequently asked questions (online)" and "Request support"
commands in the **Help** menu and the links in the **About** window open your browser or e-mail program when you
click them.

## What is sent when Pro is activated?

Only if you have entered a Pro key does the program connect to the license server: when you activate, then every
30 days to renew, and when you choose "Remove from this computer". Only three things are sent: your license key,
the product's name (`passcrop`) and a digest derived from your computer's Windows ID. The ID itself, your computer
or user name, the program version and anything about your photos are never sent.

## Is a copy of my photo kept somewhere?

No. PassCrop keeps no copy of the photo and writes no temporary file. Only the file you choose with **Save** is
written to disk. Your original file is not changed.

The location and device data (EXIF) of the original photo are not carried into the saved file.

## What is stored on my computer?

In the `%LOCALAPPDATA%\PassCrop` folder:

- `ayarlar.json`: language, theme, the size you chose last, the print resolution, the place of the window and the
  custom sizes you added (name and millimetres). No file name or folder path is stored.
- `lisans.json`: if you entered a Pro key, the key and the activation certificate the server gave.
- `log` folder: the program's technical log (start, exit, problem records). No file name, folder path or photo
  content is written to the log.
- `cokme.log`: a technical trace if the program closes unexpectedly.

In the registry, under `HKEY_CURRENT_USER\Software\Gelkansoft\PassCrop`, one value (`SonZaman`): the latest clock time
the program has seen. It is a number only, and it is used to notice a clock set back when a Pro licence is checked.

The logs leave your computer only if you send them.

In the Microsoft Store version Windows keeps this folder and the registry value inside the app's own storage area, and
removes them together with the app when you uninstall it.

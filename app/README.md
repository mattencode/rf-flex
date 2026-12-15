# RF-FLEX CPS

RF-FLEX CPS installs the RF-FLEX firmware on your radio and programs your codeplug. RF-FLEX is RadioFoundry with FLEX
paging receive (P2000). The CPS runs on your own computer, in Chrome or Edge. It sends no data to anyone.

The firmware is built automatically every day from the newest RadioFoundry. The CPS gets the newest version when it
starts (at most every 6 hours), or when you select **Get the Newest Firmware** on the home page.

## What you need

- Windows 10/11 (64-bit) or Ubuntu.
- Google Chrome or Microsoft Edge.
- The radio's USB cable.

## Install on Windows

1. Double-click `RF-FLEX-CPS-Setup-<version>.exe`.
2. The setup is not code-signed. If Windows shows "Windows protected your PC", click **More info**, then **Run anyway**.
3. Click **Yes** when Windows asks for permission. The setup needs it for the USB driver.
4. Click **Install**. Then click **Finish**: RF-FLEX CPS starts.

The setup holds everything: the app with its own Python, the newest firmware, the shortcuts and the USB driver
(WinUSB) for the radio's update mode. You do not need Zadig.

To remove: **Settings > Apps > Installed apps > RF-FLEX CPS > Uninstall**. The USB driver stays.

If the setup cannot install the USB driver, it says so. The app then works, except in the update mode. Install the
driver once with Zadig:

1. Download Zadig from <https://zadig.akeo.ie> and start it.
2. Put the radio in its update mode and connect it.
3. In Zadig, select **STM32 BOOTLOADER** or **Digital Radio in USB mode** (USB ID `0483` `DF11`). If it is not listed,
   select **Options > List All Devices**.
4. Select **WinUSB** and click **Install Driver** or **Replace Driver**.

## Install on Ubuntu

1. Unzip the package.
2. Open a terminal in the folder and type: `./install-ubuntu.sh`
3. Type your password when `sudo` asks for it. The script adds a USB rule for the radio and adds you to the
   `dialout` group.
4. Log out and in once if the script tells you to.
5. Start **RF-FLEX CPS** from the menu, or type `rf-flex-cps`.

Use Google Chrome (.deb). Chromium as a snap often has no access to the serial port.

To start without installing: `./start-ubuntu.sh`.

To remove: `./install-ubuntu.sh --remove`.

## Use

The CPS opens its own window with three parts:

- **Home**: the firmware version on this computer and the newest version. Button **Get the Newest Firmware**.
- **Radio**: update the radio, install RadioFoundry, make or restore a backup.
- **Codeplug**: read the codeplug from the radio, edit it, save it and write it to the radio.

To update the radio:

1. Turn the radio on and connect the USB cable.
2. Select **Radio** > **Update** > **Connect** and select the radio's port.
3. Select **Update**, then **Install**. Keep the radio connected until the page says that it is complete.

An update keeps your channels, settings, calibration and the voice codec.

To practice without a radio: add `#sim=dm1701` to the address of the **Radio** or **Codeplug** page.

## Where the files are

| | Windows | Ubuntu |
|---|---|---|
| Program | `C:\Program Files\RF-FLEX CPS` | `~/.local/share/rf-flex-cps/app` |
| Firmware and pages | `%LOCALAPPDATA%\RF-FLEX-CPS\sites` | `~/.local/share/rf-flex-cps/sites` |
| Log | `%LOCALAPPDATA%\RF-FLEX-CPS\rf-flex-cps.log` | `~/.local/share/rf-flex-cps/rf-flex-cps.log` |

The CPS keeps the three newest versions. It uses port 8417 on your own computer (`127.0.0.1`). It stops by itself
when you close its window.

## Problems

| Problem | What to do |
|---|---|
| "Is the repository public?" on the home page | The CPS cannot download newer firmware. The version that came in the package still works. |
| "Port 8417 is in use" | Another program uses the port. Close that program and start the CPS again. |
| The radio is not in the list of ports | Ubuntu: log out and in after the install. Windows, update mode: install the driver with Zadig (see above). |
| "No Chrome, Chromium or Edge found" | Install Google Chrome. |

## Licenses

RF-FLEX is based on RadioFoundry (MIT license). The `licenses` folder holds the licenses of RadioFoundry and of the
software in it. The AMBE voice codec is not in RF-FLEX: the installer keeps the codec on the radio.

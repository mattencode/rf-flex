#!/bin/sh
# Install RF-FLEX CPS for this user: the program, a menu entry and USB access to the radio.
# Remove: ./install-ubuntu.sh --remove
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
DEST="$HOME/.local/share/rf-flex-cps/app"
APPS="$HOME/.local/share/applications"
ICON="$HOME/.local/share/icons/hicolor/256x256/apps"
BIN="$HOME/.local/bin"
RULES=/etc/udev/rules.d/50-rf-flex-cps.rules

if [ "$1" = "--remove" ]; then
	rm -rf "$DEST" "$APPS/rf-flex-cps.desktop" "$ICON/rf-flex-cps.png" "$BIN/rf-flex-cps"
	echo "RF-FLEX CPS is removed."
	echo "Your firmware and settings are still in ~/.local/share/rf-flex-cps."
	[ -f "$RULES" ] && echo "To remove the USB rule: sudo rm $RULES"
	exit 0
fi

command -v python3 >/dev/null 2>&1 || { echo "python3 is missing. Install it with: sudo apt install python3"; exit 1; }

echo "1/3 Copying the program to $DEST"
mkdir -p "$DEST" "$APPS" "$ICON" "$BIN"
rm -f "$DEST"/rf-flex-cps-site-*.zip
cp "$HERE/rfflex_cps.py" "$DEST/"
cp "$HERE"/rf-flex-cps-site-*.zip "$DEST/" 2>/dev/null || true
cp "$HERE/rf-flex.png" "$ICON/rf-flex-cps.png"
cat > "$BIN/rf-flex-cps" <<EOT
#!/bin/sh
exec python3 "$DEST/rfflex_cps.py" "\$@"
EOT
chmod +x "$BIN/rf-flex-cps"
cat > "$APPS/rf-flex-cps.desktop" <<EOT
[Desktop Entry]
Type=Application
Name=RF-FLEX CPS
Comment=Firmware and codeplug for the radio
Exec=python3 "$DEST/rfflex_cps.py"
Icon=rf-flex-cps
Terminal=false
Categories=Utility;HamRadio;
EOT
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" 2>/dev/null || true

echo "2/3 USB access to the radio (sudo asks for your password)"
TMP=$(mktemp)
cat > "$TMP" <<'EOT'
# RF-FLEX CPS: the radio's update mode (STM32 bootloader)
SUBSYSTEM=="usb", ATTRS{idVendor}=="0483", ATTRS{idProduct}=="df11", MODE="0666"
# RF-FLEX CPS: RadioFoundry's serial port; ModemManager keeps off it
SUBSYSTEM=="tty", ATTRS{idVendor}=="1fc9", ATTRS{idProduct}=="0094", MODE="0666", ENV{ID_MM_DEVICE_IGNORE}="1"
EOT
if ! cmp -s "$TMP" "$RULES" 2>/dev/null; then
	sudo cp "$TMP" "$RULES"
	sudo udevadm control --reload-rules || true
	sudo udevadm trigger || true
fi
rm -f "$TMP"
RELOGIN=""
if ! id -nG "$USER" | grep -qw dialout; then
	sudo usermod -aG dialout "$USER"
	RELOGIN=1
fi

echo "3/3 Checking the browser"
if command -v google-chrome >/dev/null 2>&1 || command -v google-chrome-stable >/dev/null 2>&1 || command -v microsoft-edge >/dev/null 2>&1; then
	echo "Chrome or Edge found."
elif command -v snap >/dev/null 2>&1 && snap list chromium >/dev/null 2>&1; then
	sudo snap connect chromium:raw-usb || true
	echo "Only Chromium (snap) found. Its access to the serial port often fails."
	echo "If it fails, install Google Chrome: https://www.google.com/chrome/"
else
	echo "No Chrome, Chromium or Edge found. Install Google Chrome: https://www.google.com/chrome/"
fi

echo
echo "Done. Start RF-FLEX CPS from the menu or with: rf-flex-cps"
[ -n "$RELOGIN" ] && echo "Log out and in once: you were added to the dialout group (programming cables)."
exit 0

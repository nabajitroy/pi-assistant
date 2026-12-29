# Set up the Pi

## Prepare the card (on a Windows PC)

Warning: this deletes everything on the card.

1. Install Raspberry Pi Imager from raspberrypi.com/software.
2. Put the microSD card in the PC and open Imager.
3. Pick your Pi model.
4. Pick Raspberry Pi OS (64-bit).
5. Pick the SD card. Check its name and size.
6. Fill in a username, password, and Wi-Fi details.
7. Click Write and wait until it is done.
8. If Windows asks to format the card, click Cancel.

## Start the Pi

1. Keep the power off.
2. Put the card in the Pi.
3. Connect the screen, keyboard, and mouse.
4. Connect the power last.
5. Wait a few minutes for the desktop.

## Check the Pi

Open Terminal and run:

```bash
cat /proc/device-tree/model; echo; free -h; df -h /; arecord -l; aplay -l
```

## Turn it off

Click Menu > Shutdown. Do not just pull the power.

# What's new in Version 1.0

Real hardware: UNTESTED. Everything in this chapter was built and checked in CI, and some of it in a virtual machine only. Report what works and what does not on GitHub issues.

## Cyberdeck OS Control Panel

Open it from the app menu (Settings > Cyberdeck OS Control Panel). Big buttons, made for touch. It opens the settings you need most: Display, Network, Sound, Power, Updates, Install Extras, "I came from Windows", Artex, AIME, Project Nomad, Project Nomad Setup, Backups (snapshots) and this manual. A button for an app that is not installed is greyed out and says how to get it.

## I came from Windows

Starts once after your first login on an installed system (not on the live USB), and is in the app menu any time. Pick a Windows 10 or Windows 11 style taskbar. Your current layout is saved first, and Undo puts it back. The second tab lists the Windows apps you know and the Linux app that does the same job, with an Open button, or a Get it button that opens Install Extras.

## Convert to MP4

In Dolphin, right-click one or more video files and pick Convert to MP4. The new file is saved next to the original (H.264, AAC sound, ready for the web). It never overwrites anything: if the name is taken, it adds "(converted)". A popup tells you when it is done.

## Apps in both editions

Lite and Full now both have: Java 25 (Ghidra 12.2 needs it), Okular (reads this manual), Cheese (webcam), ffmpeg, LibreOffice Writer, Calc and Impress, and VS Code. The duplicate VS Code menu entry is gone.

## Install Extras: new apps

- Development: Android Studio, GitHub Desktop and the gh command, GitHub Copilot for VS Code, ESPHome (run cyberdeck-esphome-dashboard for the web dashboard), ESP Web Tools (esptool-js, opens in the browser), ESP-Flasher.
- Games: Waydroid (Android apps; needs a Wayland session, run "waydroid init" once).
- Office: GnuCash, KMyMoney, HomeBank, Money Manager Ex, Firefly III (runs in Docker at http://127.0.0.1:8095, this computer only).
- Math: Qalculate, KCalc, GNU Octave, gnuplot, R, PSPP.
- Navigate (was Education in the app menu): GPXSee, QGroundControl, GPSBabel (command line), Seeker.
- Utilities: qFlipper, K3b. Multimedia: K3b.
- Radio (new): SDR++, Gqrx, SDRconnect, GNU Radio, SigDigger, QSpectrumAnalyzer.

## Steam

The first time Steam starts it downloads and updates itself, which can take several minutes with no window. A one-time notice now says so.

## Project Nomad

Project Nomad Setup now installs every Nomad app for you except Vaultwarden (install that one yourself from the Nomad page if you want it). Artex, AIME and Nomad share one Ollama on this computer, so models are downloaded once and nothing fights over port 11434. On Full with an NVIDIA card, the NVIDIA Container Toolkit is installed so Docker apps can use the GPU.

## Home folder fix

If an installer ever left ~/.local/share/applications owned by root (menu entries you could not change), it is fixed at every boot and after Install Extras.

## Browser

Google Chrome is the default web browser. Brave stays installed, so you can switch back to it in System Settings > Default Applications. Chrome comes from Google's own download, not from inside the ISO, so it installs about two minutes after the first time you are online. Until then, links open in Brave. A live USB session forgets Chrome when you power off, so it downloads again on the next live boot.

## Install All Suggested Apps

In Install Extras, the row "Install All Suggested Apps" ticks the whole suggested list. It shows every app by name, with the count, before anything installs, and Back returns you to the checklist.

## Look and feel

The boot menu, boot and shutdown screens, login screen, lock screen and wallpaper share the circuit picture, with Cyberdeck OS Light and Dark colour schemes. The installer shows the Cyberdeck OS circuit splash.

## Installing Version 1.0

Version 1.0 is installed from the ISO (Full or Lite). It is not an upgrade script for older test builds.

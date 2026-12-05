# Optional GRUB background

This directory is not the boot default. The default theme stays
`/usr/share/grub/themes/cyberdeck/theme.txt` and the default background
stays `background.png`.

`background-sitebg-1024x768.png` and `background-sitebg-1920x1080.png` are
the circuit-board picture. To try one without changing the menu theme, set
`GRUB_BACKGROUND` to that file and leave `GRUB_THEME` as it is.

`theme.txt` here uses the 1024x768 circuit picture. Its menu borders are
the `menu_*.png` and `select_*.png` files in the parent directory. Copy
those in before setting `GRUB_THEME` to this directory.

None of this art has been tested on real hardware.

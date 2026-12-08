# vga

Bochs VBE Dispi / QEMU `vga` & optional `virtio-gpu` scanout IP (`RegIf` APB4 slave).

## Features

- Bochs VBE Dispi ID (`0xB0C5`), resolution/BPP/enable (`XRES`, `YRES`, `BPP`, `ENABLE`, `BANK`), CRTC + Palette DAC (`CRTC_IDX/DATA`, `DAC_IDX/DATA`).
- Parameterized framebuffer window (`fbWords`, 32-bit pixels mapped at `0x400..`) with bank offset support and VSync / scanout IRQ.
- Selectable `profile`: `bochs_vbe` or `virtio_gpu`.

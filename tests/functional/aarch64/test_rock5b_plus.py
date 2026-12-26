#!/usr/bin/env python3
#
# Functional tests for the Radxa ROCK 5B+
#
# SPDX-License-Identifier: GPL-2.0-or-later

from qemu_test import Asset, LinuxKernelTest
from qemu_test import exec_command_and_wait_for_pattern


class Rock5BPlusMachine(LinuxKernelTest):

    ASSET_IMAGES = Asset(
        ('https://github.com/processmission/qemu-machine-images/releases/'
         'download/v1.5.0/aarch64-rock-5b-plus-v1.5.0.tar.zst'),
        '64a6dfe634e372e8426be6b9867e469572e981b48ae7d86f5ec51d1b156ffac8')

    KERNEL_COMMAND_LINE = (
        'console=ttyS2,1500000n8 '
        # The generated UART node has a fixed frequency but no CRU clocks.
        'earlycon clk_ignore_unused '
        'loglevel=7 rdinit=/init'
    )

    def setUp(self):
        super().setUp()
        self.set_machine('rock-5b-plus')
        self.require_accelerator('tcg')
        self.vm.set_console()

    def add_common_args(self):
        self.vm.add_args(
            '-accel', 'tcg',
            # Allow the SDK's console bursts to drain without FIFO overruns.
            '-global', 'dw8250.fifo-size=64',
            '-smp', '1',
            '-m', '1G',
            '-display', 'none',
            '-monitor', 'none',
            '-no-reboot',
        )

    def prepare_images(self):
        archive_path = self.uncompress(
            self.ASSET_IMAGES,
            target='aarch64-rock-5b-plus-v1.5.0.tar',
            format='zstd')
        self.archive_extract(archive_path, format='tar')

    def wait_for_linux_shell(self):
        self.wait_for_console_pattern('Linux version 6.1.43-15-rk2312')
        self.wait_for_console_pattern('Machine model: Radxa ROCK 5B+')
        self.wait_for_console_pattern('Run /init as init process')
        self.wait_for_console_pattern('=== init done, exec sh ===')
        self.wait_for_console_pattern('~ #')
        exec_command_and_wait_for_pattern(
            self, 'uname -r', '6.1.43-15-rk2312')

    def test_aarch64_rock5b_plus_direct_linux_boot(self):
        self.prepare_images()
        kernel_path = self.scratch_file('images', 'Image')
        initramfs_path = self.scratch_file('images', 'rootfs.cpio.gz')
        dtb_path = self.scratch_file('images', 'rock-5b-plus.dtb')

        self.add_common_args()
        self.vm.add_args(
            '-kernel', kernel_path,
            '-dtb', dtb_path,
            '-initrd', initramfs_path,
            '-append', self.KERNEL_COMMAND_LINE,
        )

        self.vm.launch()
        self.wait_for_linux_shell()

    def test_aarch64_rock5b_plus_firmware_linux_boot(self):
        self.prepare_images()
        disk_path = self.scratch_file('images', 'rock-5b-plus-linux.raw')

        self.add_common_args()
        self.vm.add_args(
            '-drive',
            f'file={disk_path},if=sd,index=0,format=raw,snapshot=on',
        )

        self.vm.launch()
        self.wait_for_console_pattern('DDR 9fffbe1e78')
        self.wait_for_console_pattern('U-Boot SPL rknext-2017.09-33')
        for component in ('atf-1', 'uboot', 'fdt', 'atf-2', 'atf-3'):
            self.wait_for_console_pattern(f'## Checking {component}')
            self.wait_for_console_pattern('+ OK')
        self.wait_for_console_pattern(
            'Jumping to U-Boot(0x00200000) via ARM Trusted Firmware')
        self.wait_for_console_pattern('U-Boot rknext-2017.09-33')
        self.wait_for_console_pattern('Found /boot/extlinux/extlinux.conf')
        self.wait_for_console_pattern('Starting kernel ...')
        self.wait_for_linux_shell()


if __name__ == '__main__':
    LinuxKernelTest.main()

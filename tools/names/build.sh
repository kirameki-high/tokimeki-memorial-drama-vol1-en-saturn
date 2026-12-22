#!/bin/sh
# Reassemble the name-entry (SUBS1) and dialogue (DISPLAY) patches. Needs binutils-sh4-linux-gnu.
set -e
cd "$(dirname "$0")"
AS="sh4-linux-gnu-as --isa=sh2 -big"
CODE=${CODE:-0x0023c000}
$AS --defsym NAME_BUDGET=${NAME_BUDGET:-64} --defsym FIELD_Y0=${FIELD_Y0:-0} --defsym TAB_Y0=${TAB_Y0:-1} --defsym PEN_DX=${PEN_DX:-1} -o subs1_names.o subs1_names.s
sh4-linux-gnu-ld -EB -Ttext=$CODE -o subs1_names.elf subs1_names.o
sh4-linux-gnu-objcopy -O binary subs1_names.elf subs1_names.bin
sh4-linux-gnu-nm subs1_names.elf | awk '$3 ~ /^(my_|kprw|stub|S_src|F_main|F_save|blob_end)/{print}' > subs1_names.sym
$AS -o disp_names.o disp_names.s
sh4-linux-gnu-objcopy -O binary disp_names.o disp_names.bin
rm -f *.o *.elf
ls -l *.bin; cat subs1_names.sym

#!/bin/bash
# Cloud half of the igloo final render: frames 440..878 at 1080x1920 -> render/igloo_final_b.mp4 (no audio;
# the PC's script joins it with part A and lays the soundtrack). Resumable.
cd "$(dirname "$0")/.."
D=out/igloo/final; mkdir -p $D
s=440; while [ -f $D/$(printf %04d $s).png ] && [ $s -le 878 ]; do s=$((s+1)); done
[ $s -le 878 ] && .venv/bin/python scenes/igloo_style.py --scale 100 --samples 16 --start $s --end 878 --out $D
.venv/bin/python -m toonreel.qa --frames $D
.venv/bin/python -m toonreel.compose_koi --frames $D --meta assets/igloo/meta_style.json --words assets/igloo/words.json --out render/igloo_final_b.mp4
echo ALLDONE

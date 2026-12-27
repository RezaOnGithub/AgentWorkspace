#!/bin/bash
# encode.sh IN.nut OUT.mp4 [--444] [--fps N] [--crf N=16] [--preset P=slower] — lossless capture -> H.264 for sharing.
# Prints the size and PSNR/SSIM against the capture, in RGB. --444 keeps full colour resolution (sharper coloured
# edges and text), but many browsers and hardware decoders cannot play it.
# Frames are renumbered to an even rate, by default that of the capture. Gaps in a capture get lost that way and shorten
# the result; this warns, video-check.py says more.
set -euo pipefail
[ $# -ge 2 ] || { sed -n '2,6p' "$0" >&2; exit 2; }
in=$1 out=$2; shift 2; pf=yuv420p fps='' crf=16 preset=slower
while [ $# -gt 0 ]; do case $1 in
  --444) pf=yuv444p; shift;; --fps) fps=$2; shift 2;; --crf) crf=$2; shift 2;; --preset) preset=$2; shift 2;;
  *) echo "unknown option $1" >&2; exit 2;; esac; done
mkdir -p "$(dirname "$out")"
times=$(ffprobe -v error -select_streams v -show_entries packet=pts_time -of csv=p=0 "$in" | tr -d , | sort -g)
rate=$(awk 'NR > 1 {print $1 - p} {p = $1}' <<<"$times" | sort -g | awk '{d[NR] = $1} END {if (NR) printf "%.0f", 1 / d[int((NR + 1) / 2)]}')
: "${fps:=${rate:-60}}"
[[ $fps =~ ^[1-9][0-9]*$ ]] || { echo "--fps must be a whole number" >&2; exit 2; }
sws=flags=lanczos+accurate_rnd+full_chroma_int+full_chroma_inp
even="crop=trunc(iw/2)*2:trunc(ih/2)*2:0:0"            # 4:2:0 needs even sizes; trims at most 1 px, no scaling
# Convert with BT.709 and say so in the file. Untagged, players guess the matrix from the size, and colours shift.
ffmpeg -v error -nostdin -y -i "$in" -r "$fps" -an \
  -vf "setpts=N/($fps*TB),$even,scale=out_color_matrix=bt709:out_range=tv:$sws,format=$pf,setparams=range=tv:color_primaries=bt709:color_trc=iec61966-2-1:colorspace=bt709" \
  -c:v libx264 -preset "$preset" -tune animation -crf "$crf" -x264-params aq-mode=3 -g $((fps * 2)) \
  -color_range tv -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 -movflags +faststart "$out"
q=$(ffmpeg -hide_banner -nostdin -i "$out" -i "$in" -lavfi "[0]setpts=N/($fps*TB),scale=in_color_matrix=bt709:in_range=tv:$sws,format=gbrp,split[a][b];[1]setpts=N/($fps*TB),$even,format=gbrp,split[r][s];[a][r]ssim;[b][s]psnr" -f null - 2>&1 |
  sed -nE 's/.*SSIM.*All:([0-9.]+).*/SSIM \1/p; s/.*PSNR.*average:([0-9.inf]+) min:([0-9.inf]+).*/PSNR \1 dB (worst frame \2)/p' | paste -sd ' ')
echo "$out: $(stat -c %s "$out") bytes, $pf, $q"
awk -v fps="$fps" -v rate="${rate:-$fps}" 'NR == 1 {a = $1} {b = $1} END {was = b - a + 1 / rate; is = NR / fps
  printf "%.2f s at %d fps; the capture took %.2f s\n", is, fps, was
  if (is / was < .98 || is / was > 1.02) print "WARNING: the result does not play at the speed of the capture" > "/dev/stderr"}' <<<"$times"

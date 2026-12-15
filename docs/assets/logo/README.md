# Caudal logo

`caudal.svg` is the source. The PNGs are renders of it at fixed sizes, made with:

```sh
for n in 1024 512 256 128 64 32; do rsvg-convert -w $n -h $n caudal.svg -o caudal-$n.png; done
```

Two peaks from the Caudal Labs mark, with a stream flowing out of them. The dots on the stream fade from front to back: what came up recently is brightest, older items fade.

Used for the Glama listing thumbnail.

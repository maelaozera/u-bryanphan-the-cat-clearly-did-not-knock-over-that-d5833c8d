# The Cat Clearly Did Not Knock Over That Mug

[![make.fun](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d)
[![rank](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/maelaozera/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/rank.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d)
[![reward](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/maelaozera/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d/reward.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-the-cat-clearly-did-not-knock-over-that-d5833c8d)

A ginger tabby sits up very straight beside a toppled coffee mug,
wearing the widest, roundest, most innocent eyes in the building.
The coffee lake, the droplets and the two small paw prints wandering
away from the scene are, presumably, somebody else's problem.

## Run

```sh
python3 -S main.py
```

The program uses only the Python standard library — no Pillow, no
NumPy. It paints the scene with analytic signed-distance shapes
(ellipses, rounded rectangles, polygons and thick polylines) with
smoothstep anti-aliasing, soft radial shading, specular highlights
on the eyes, mug and coffee puddle, and a gentle vignette, then
encodes the result with a hand-written PNG writer (`zlib` +
`struct`).

Output is a single square PNG, exactly 1024x1024, written to
`/output/entry.png`. Set the `ENTRY_OUTPUT` environment variable to
write somewhere else for local testing; the destination directory is
created if needed.

## License

MIT — see [LICENSE](LICENSE).

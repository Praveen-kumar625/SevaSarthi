# Font loading decision (cycle 18, 26 Dec 2026)

## Decision

No webfont is downloaded. The citizen page uses the device system
stack only:

```css
font-family: system-ui, -apple-system, "Segoe UI", Roboto,
  "Noto Sans Devanagari", sans-serif;
```

The previously named Hind/Poppins were never loaded (no `@font-face`,
no external request), so naming them only implied a design that was
not delivered and rendered inconsistently on the rare device that
happens to have them installed. Both names were removed from
`frontend-app/src/styles.css` and `frontend-app/tailwind.config.js`
in cycle 18. The static fallback page already used a system stack.

## Why not self-host (measured, not guessed)

Self-hosting was checked offline on 26 Dec 2026:

- Noto Sans Devanagari is present on this machine (Regular 224 KB,
  Bold 233 KB as TTF). Subsetting Regular to Devanagari + basic
  Latin with fontTools produced a 57 KB woff2; Regular + Bold would
  be roughly 114 KB before any Latin brand font.
- The whole citizen JS bundle is about 55 KB gzip (cycle 15 build).
  The fonts alone would roughly triple the first-load payload for
  the low-end phones and slow networks this page is built for.
- Android already ships Noto Sans Devanagari, and iOS falls back
  per-glyph to its Devanagari font, so Hindi text renders correctly
  today with zero download. This is a device-rendering statement,
  not a real-device proof — no device test has run yet (BUG-13).
- Copying a system font binary into the repo also needs its licence
  text shipped alongside it; that was not done, so no font binary
  was added.

## Why not a hosted font service

An external font request (for example Google Fonts) would add a
third-party request to a citizen page that currently makes none,
with the privacy and offline consequences that carries. Rejected
for this product.

## Revisit when

- A brand font is actually chosen for the citizen page, and
- subset woff2 files plus their licence text are committed, and
- the added kilobytes are accepted against the performance budget
  with a fresh Lighthouse run on the deployed page.

Until then the honest description is: system fonts, Hindi via the
device's Devanagari fallback, no font download.

# Tools_C 4.5.10 · Visual review

Local update, 2026-12-17. Core baseline 4.5.8, private entrypoint baseline
4.5.9. Existing 34 owners, nine aliases, receipt schemas and adapter stay in
place. The standalone 3d-artist Skill is not required.

1. [Production Lookdev](../skills/production-lookdev-gate/SKILL.md) checks one
   difficult junction in context before replication. A local trial cannot clear
   an entire category. Production handoff fields, statuses and reopen triggers stay.
2. [Reference registration](../skills/blender-pipeline/references/techniques/reference-registration.md)
   adds the optional frame grid. Select landmarks when planning a close match,
   compare at blockout and recheck clean views after an authorized change.
   [Agent Vision](agent-vision.md) keeps the original schema and calibration rules.
3. [Artistic review](../skills/verification/references/dual-verification.md)
   examines first read, identifying relationships, vulnerable angles, light and
   protected qualities. Preserve blind review, current evidence and separate
   technical decisions. No extra stage, score, engine gate or asset edit right.

## Offline use and checks

Open [reference_grid.html](../tools/reference_grid.html) locally. Choose two
images with the same crop and proportions. Look at clean frames first. Enable
the grid and click corresponding visible features. Compare signed percentage
points and pixel equivalents on the render. Reset between features. Toggle
points, grid and grayscale off before judging the result. No uploads or masks.
For a true metric use the existing calibrated comparison protocol.

Run the normal Tools_C check. The optional command
`node tests/test_reference_grid.js` checks coordinate conventions and a simulated
display. The core checker still uses Python's standard library. Run the existing
[behavioral trials](../skills/verification/references/behavioral-tests.md)
before attributing any quality gains to this update.

## Contributors

[StudioIgor / @studioigor](https://github.com/studioigor) authored 3d-artist-skill.
Adapted ideas from the following sections of the MIT-licensed source.

- [Lines 16–29](https://github.com/studioigor/3d-artist-skill/blob/2de782b8afac1f59d8c8ac136f027e3a62ff0b28/SKILL.md#L16-L29) — early contextual test of one difficult area.
- [Lines 31–38](https://github.com/studioigor/3d-artist-skill/blob/2de782b8afac1f59d8c8ac136f027e3a62ff0b28/SKILL.md#L31-L38) — grid, frame-relative measurements and camera versus local error diagnosis.
- [Lines 10–14](https://github.com/studioigor/3d-artist-skill/blob/2de782b8afac1f59d8c8ac136f027e3a62ff0b28/SKILL.md#L10-L14) and [40–53](https://github.com/studioigor/3d-artist-skill/blob/2de782b8afac1f59d8c8ac136f027e3a62ff0b28/SKILL.md#L40-L53) — identity, competing accents and testing the weakest view.

The integration, viewer and tests are Tools_C work. Original license follows.

```text
MIT License

Copyright (c) 2026 studioigor

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

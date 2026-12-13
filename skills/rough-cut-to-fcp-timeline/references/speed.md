# Speed (step 2.3)

## Rules

| Rule | Value |
|---|---|
| Unit | **The whole segment** (one row of the cut plan). Never cut a segment into pieces to speed them separately |
| Speaking rate | Syllables ÷ seconds of actual speech (pauses not counted) |
| Target | **4.6** syllables per second of actual speech (about 276 per minute) |
| Step 1: pace speed | 4.6 ÷ the segment's measured rate, kept between **95% and 135%** |
| Step 2: overall speed-up | Every step-1 speed **× 1.15**, put on the clips themselves |
| Final speed | Step 1 × 1.15, so **109% to 155%** |

- Speed is set only after the content is fixed, and never adds a cut.
- Pauses inside a segment change speed together with it.
- Fast segments are slowed slightly in step 1 (95%–98%); after × 1.15 they still end at 109%–113%, so no clip is slower than it was recorded.

| Measured rate | Step 1 | Rate after step 1 | Final (× 1.15) | Final rate |
|---|---|---|---|---|
| 3.2 | 135% (limit) | 4.32, falls short (listed in the summary) | 155% | 4.97 |
| 3.6 | 128% | 4.6 | 147% | 5.29 |
| 4.2 | 110% | 4.6 | 126% | 5.29 |
| 4.6 | 100% | 4.6 | 115% | 5.29 |
| 5.0 | 95% (limit) | 4.75 | 109% | 5.46 |

In practice step 1 lands at about 160–175 words per minute, and the final video at about 185–200.

## Where 4.6 comes from

Three Jeff Su videos (about 8,700 words) measured **4.45, 4.55 and 4.84** syllables per second of actual speech; 4.6 is the average. Only his speaking rate is used, not his pauses.

| | Jeff Su (3 videos) | Our own cut before adjusting |
|---|---|---|
| Words per minute | 172, 182, 191 | 150 |
| Syllables per second of actual speech | 4.45, 4.55, 4.84 | 4.21 |
| Pause points (commas, sentence ends) per 100 words | 11 | 19 |

His speech itself was only about 9% faster than ours. The bigger gap was pauses: ours were longer and our script had almost twice as many pause points. The 1.15 on top is a personal preference for a punchier feel.

## Why syllables per second, not words per minute

Words differ in length: in a 10-second segment a few long words make words per minute look slow when the speech isn't. And leaving pauses out separates "speaks slowly" from "pauses a lot". Words per minute is fine only for whole-video estimates.

## How the rate is measured (`pace_measure.py`)

- **Syllables** are estimated from Whisper's words by a spelling rule (vowel groups plus a short list of special words). English only.
- **Seconds of actual speech** leave out pauses: anything quieter than the file's average level minus 13 dB that lasts at least 0.18 s.
- Speech pieces with fewer than 14 syllables are too short to measure alone; they share a speed with a neighbour.
- A segment with nothing measurable stays at 100% (before the × 1.15).

**Known weakness.** The spelling rule miscounts tech words: "API" counts as 2 syllables but is said as 3; "FCPXML" counts as 1 but is said as 6; "2026" counts as 4 but is said as 5. A segment full of these looks slower than it is and gets sped up too much. If one sounds rushed, add the words to `SPECIAL` in `pace_measure.py`, or lower that clip's speed in Final Cut Pro.

**Two runs can differ by a few frames per segment**, because two transcriptions of the same sound don't give exactly the same words. That's normal.

## Changing the standard

`clip_speed_plan.py WORK PLAN FILES TARGET MAX OVERALL`

| Want | Pass |
|---|---|
| Default | `4.6 1.35 1.15` |
| Calmer overall | `4.6 1.35 1.05` (or `1` for no overall speed-up) |
| No pace evening, only an overall speed-up | `0 1.35 1.15` |
| No speed change at all | `0 1.35 1` |
| Non-English video | `0 1.35 1.15` (the syllable counter is English-only) |

What was tried and dropped: giving every stretch of speech and every pause its own speed, with pause targets from Jeff Su. All checks passed, but sound and picture felt out of sync and the flow was choppy. One speed per whole segment sounds natural.

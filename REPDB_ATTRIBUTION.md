# RepDB attribution and license notice

Exercise data and free-tier illustrations by [RepDB](https://repdb.co).

The included RepDB media is used inside the LockIn application under the
[RepDB Free Tier License](https://github.com/RepDB/exercise-dataset/blob/main/LICENSE-DATA.md).

The free-tier license requires visible attribution and prohibits republishing,
reselling, or repackaging the media or derived GIFs as a standalone dataset or
API. RepDB images must not be used as input, reference, training, or conditioning
material for generative AI. Paid or premium sample media is not included.

Source repository: https://github.com/RepDB/exercise-dataset

## Presentation media review

The [publisher's free tier terms](https://raw.githubusercontent.com/RepDB/exercise-dataset/main/LICENSE-DATA.md)
cover the flat WebP source images. LockIn uses its local sequences of those
images in the application. These are distinct from RepDB's paid animations.
The mapping in `exercise_media.py` retains each source path and RepDB ID.
The application footer links to RepDB. The review relied on that mapping
and the project attribution record, without independently tracing binary files.

The following 66 exercise IDs had GIF mappings with no documented reuse
license. The app now uses its existing LockIn cover for each available exercise
at `static/illustrations/exercises/exercise-{id}.webp` with the written steps.
The covers are project assets, not newly licensed third-party animations.
Confirm rights to the project artwork before public redistribution.

    5 14 18 20 21 22 23 24 27 29 31 38 40 41 43 44 45 47 49 50 51 52
    54 55 57 58 59 60 65 66 67 69 71 72 75 79 85 89 92 96 98 101 102
    103 108 116 118 120 123 124 127 129 130 137 138 140 141 143 144
    146 148 149 150 151 168 171

Original paths remain in the mapping for audit. IDs 118 and 171 shared a
file. Flask blocks unapproved exercise GIFs, including direct requests.
Do not expose the raw directory through a separate static host or distribute
those files in a public source archive without permission. No originals or
watermarks were edited. This review is limited to GIFs.

# Words that are things

- **1 to 3 words in one picture, 4 at most.** Each on its own thing in its own depth. The next one is already seen, small and dark, further along the way. Never a block of three or four rows.
- **The thing was there before the word.** Board, gate, sail, roof, wave, train, bread, moon: seen first, then the word switches on, breaks out, freezes, grows, gets lit by the passing lamp, exactly when it is sung (complete at most .1 s after the start of the voice, never before .15 s before it).
- **Spent words leave:** go dark, turn to stone, sink, drop, burn down, are blown away, stay behind the lens. By the time the next word is read the old one no longer shines.
- **Never the same kind of place twice in a row,** and a new letter model for every land (`letters.KIND`, or your own from boxes).
- The key word of the line (the feeling, not the small words) may fill half the picture. Small words ride along on small things.
- **On the line of flight.** Then it hardly moves in the picture although everything races. A word at the side of the way is only readable for one short word.
- Size: 6 to 12 % of the picture high, at most 85 % of the width at the *nearest* point of the camera, 45 px free at the sides, roughly 12 to 60 % from the top, nothing important in the lowest 12 %.
- Readable at least .6 s, the last word before a fast move at least .3 s after it is complete.
- Brightness against what is behind it, not only colour: light on dark or dark on light. If the background is busy, the thing brings its own calm board.
- Nothing crosses it: leaves, snow, hands, hair have lanes beside it.
- Spelled exactly as in the user's text. The words exist only in the git-ignored `lyrics/`; code and plans say 3.2 for the second word of line 3.

Check: `check.sh <scene>` (seconds, size, edge, speed) and then real pictures at 270 px, because the check sees solid things in front of a word, but not bad contrast or snow from the shader.

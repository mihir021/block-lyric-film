"""Chosen frames side by side with their numbers, to judge a movement:  peek.py <folder with frames | film.mp4> <out.jpg> <from:to:step | 3,8,20> [columns] [tile width]

The numbers are the names of the pictures (= film frames), so a folder with only a few frames works too."""
import glob
import os
import sys

from PIL import Image, ImageDraw


def frames(src):
    if os.path.isdir(src):
        return {int(os.path.splitext(os.path.basename(p))[0]): (lambda p=p: Image.open(p).convert("RGB")) for p in sorted(glob.glob(src + "/*.jpg") + glob.glob(src + "/*.png"))}
    import cv2
    v = cv2.VideoCapture(src)

    def grab(f):
        v.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, im = v.read()
        return Image.fromarray(im[:, :, ::-1])
    return {f: (lambda f=f: grab(f)) for f in range(int(v.get(cv2.CAP_PROP_FRAME_COUNT)))}


def main(src, out, spec, cols=10, w=190):
    have = frames(src)
    fps = 30
    if not os.path.isdir(src):
        import cv2
        fps = cv2.VideoCapture(src).get(cv2.CAP_PROP_FPS) or 30
    elif "final60" in os.path.abspath(src):
        fps = 60
    if ":" in spec:
        a, b, s = (int(v) for v in spec.split(":"))
        pick = [f for f in range(a, b, s) if f in have]
    else:
        pick = list(have) if spec == "all" else [int(v) for v in spec.split(",") if int(v) in have]
    cols, w = min(int(cols), len(pick)), int(w)
    ims = [have[f]() for f in pick]
    h = round(ims[0].height * w / ims[0].width)
    sheet = Image.new("RGB", (cols * w, -(-len(ims) // cols) * h))
    for i, (f, im) in enumerate(zip(pick, ims)):
        im = im.resize((w, h), Image.LANCZOS)
        ImageDraw.Draw(im).text((4, 3), f"{f}  {f / fps:.2f}", fill=(255, 255, 0), stroke_width=2, stroke_fill=(0, 0, 0))
        sheet.paste(im, (i % cols * w, i // cols * h))
    sheet.save(out, quality=88)
    print(out, sheet.size, len(ims), "frames")


if __name__ == "__main__":
    main(*sys.argv[1:])

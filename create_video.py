import asyncio, json, os, random, subprocess, textwrap
from pathlib import Path
import edge_tts
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)

def font(size):
    candidates = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                  "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def wrap(draw, text, f, max_width):
    words, lines, line = text.split(), [], ""
    for word in words:
        test = (line + " " + word).strip()
        if draw.textbbox((0,0), test, font=f)[2] <= max_width:
            line = test
        else:
            if line: lines.append(line)
            line = word
    if line: lines.append(line)
    return lines

def make_background(text, path):
    w, h = 1080, 1920
    im = Image.new("RGB", (w,h), (12, 20, 42))
    d = ImageDraw.Draw(im)
    # layered geometric motion-graphic look
    for i in range(18):
        x = (i * 173) % w
        y = (i * 271) % h
        r = 90 + (i % 5) * 28
        d.ellipse((x-r,y-r,x+r,y+r), outline=(28,55,91), width=5)
    d.rounded_rectangle((75, 330, 1005, 1550), radius=48, fill=(19,35,65), outline=(65,112,165), width=4)
    title = "DID YOU KNOW?"
    tf = font(68)
    box = d.textbbox((0,0), title, font=tf)
    d.text(((w-(box[2]-box[0]))/2, 475), title, font=tf, fill=(94,220,255))
    f = font(64)
    lines = wrap(d, text, f, 800)
    line_h = 92
    y = 730 + max(0, (600-len(lines)*line_h)//2)
    for line in lines:
        box = d.textbbox((0,0), line, font=f)
        d.text(((w-(box[2]-box[0]))/2, y), line, font=f, fill="white")
        y += line_h
    d.text((95, 1635), "FACTS • SCIENCE • CURIOSITY", font=font(34), fill=(160,190,220))
    im.save(path)

async def main():
    facts = json.loads((ROOT/"data/facts.json").read_text(encoding="utf-8"))
    # Deterministic rotation based on date/run index avoids repeating the same item immediately.
    idx = int(os.getenv("GITHUB_RUN_NUMBER", "1")) % len(facts)
    item = facts[idx]
    script = item["fact"]
    (OUT/"current.json").write_text(json.dumps(item, ensure_ascii=False, indent=2))
    bg, audio, video = OUT/"frame.png", OUT/"voice.mp3", OUT/"short.mp4"
    make_background(script, bg)
    voice = os.getenv("TTS_VOICE", "en-US-AriaNeural")
    await edge_tts.Communicate(script, voice, rate="+3%", pitch="+0Hz").save(str(audio))
    # 9:16 video with subtle zoom/pan, narration and H.264 output
    subprocess.run([
      "ffmpeg","-y","-loop","1","-i",str(bg),"-i",str(audio),
      "-vf","scale=1080:1920,zoompan=z='min(zoom+0.0005,1.06)':d=1:s=1080x1920:fps=30,format=yuv420p",
      "-c:v","libx264","-tune","stillimage","-c:a","aac","-b:a","128k",
      "-shortest","-movflags","+faststart",str(video)
    ], check=True)
    print(f"Created {video}; source: {item['source']}")

if __name__ == "__main__":
    asyncio.run(main())

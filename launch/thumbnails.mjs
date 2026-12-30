// Generate responsive WebP thumbnails from the dashboard captures.
// Original PNGs remain the full-size evidence linked from each figure.
import { chromium } from "playwright-core";
import { mkdirSync, writeFileSync, readdirSync, readFileSync } from "node:fs";
import { createHash } from "node:crypto";
const browser = await chromium.launch({
  executablePath: process.env.CHROME_BIN || "/usr/bin/chromium",
});
try {
  const page = await browser.newPage();
  mkdirSync("media/thumb", { recursive: true });
  const manifest = {};
  for (const path of [
    "audit",
    "failure",
    "verified",
    "mission",
    "pipeline",
    ...readdirSync("media/product")
      .filter((file) => file.endsWith(".png"))
      .map((file) => "product/" + file.slice(0, -4)),
  ]) {
    const input = readFileSync("media/" + path + ".png");
    const url = await page.evaluate(
      async (data) => {
        const img = new Image();
        img.src = data;
        await img.decode();
        const canvas = document.createElement("canvas");
        canvas.width = 760;
        canvas.height = Math.round(
          (canvas.width * img.naturalHeight) / img.naturalWidth,
        );
        const ctx = canvas.getContext("2d");
        ctx.imageSmoothingQuality = "high";
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        return canvas.toDataURL("image/webp", 0.88);
      },
      "data:image/png;base64," + input.toString("base64"),
    );
    const target = path.split("/").at(-1);
    manifest[target] = createHash("sha256").update(input).digest("hex");
    writeFileSync(
      "media/thumb/" + target + ".webp",
      Buffer.from(url.split(",")[1], "base64"),
    );
  }
  writeFileSync(
    "media/thumb/index.json",
    JSON.stringify(manifest, null, 2) + "\n",
  );
} finally {
  await browser.close();
}

import { createServer } from "node:http";
import { readFileSync, statSync } from "node:fs";
import { resolve, extname, sep } from "node:path";
import { pathToFileURL } from "node:url";
const root = resolve("dist");
const mime = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css",
  ".js": "text/javascript",
  ".svg": "image/svg+xml",
  ".webp": "image/webp",
  ".png": "image/png",
  ".woff2": "font/woff2",
  ".xml": "application/xml",
  ".json": "application/json",
  ".webm": "video/webm",
  ".txt": "text/plain",
  ".zip": "application/zip",
  ".tgz": "application/gzip",
  ".vsix": "application/octet-stream",
};
export function preview(port = 0) {
  const server = createServer((req, res) => {
    try {
      const url = new URL(req.url, "http://127.0.0.1");
      let path = resolve(root, "." + decodeURIComponent(url.pathname));
      if (!path.startsWith(root + sep) && path !== root) throw Error();
      if (statSync(path).isDirectory()) {
        if (!url.pathname.endsWith("/")) {
          res.writeHead(308, { location: url.pathname + "/" + url.search });
          res.end();
          return;
        }
        path += "/index.html";
      }
      const data = readFileSync(path);
      res.setHeader(
        "Content-Type",
        mime[extname(path)] || "application/octet-stream",
      );
      res.setHeader("X-Content-Type-Options", "nosniff");
      res.setHeader("Referrer-Policy", "no-referrer");
      res.setHeader("Cache-Control", "no-cache");
      if (path.endsWith(".webm")) {
        res.setHeader("Accept-Ranges", "bytes");
        const range = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range || "");
        if (range && (range[1] || range[2])) {
          const first = range[1]
            ? Number(range[1])
            : Math.max(data.length - Number(range[2]), 0);
          const end =
            range[1] && range[2]
              ? Math.min(Number(range[2]), data.length - 1)
              : data.length - 1;
          if (first > end) {
            res.writeHead(416, { "Content-Range": "bytes */" + data.length });
            return res.end();
          }
          res.writeHead(206, {
            "Content-Range": `bytes ${first}-${end}/${data.length}`,
            "Content-Length": end - first + 1,
          });
          return res.end(data.subarray(first, end + 1));
        }
      }
      res.setHeader("Content-Length", data.length);
      res.end(data);
    } catch {
      res.writeHead(404, { "Content-Type": "text/html; charset=utf-8" });
      res.end(readFileSync(root + "/404.html"));
    }
  });
  return new Promise((done, reject) =>
    server.once("error", reject).listen(port, "127.0.0.1", () => done(server)),
  );
}
if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(process.argv[1]).href
) {
  const s = await preview(Number(process.env.PORT || 4321));
  console.log("AfterCode website · http://127.0.0.1:" + s.address().port + "/");
}

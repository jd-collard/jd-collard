// Optional offline renderer for the note images checked into GitHub Pages.
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");

const face = (name, file, style = "normal") => {
  const font = fs.readFileSync(path.join(__dirname, "..", "fonts", file + ".woff2")).toString("base64");
  return `@font-face { font-family:${name}; font-style:${style}; font-weight:100 900;
    src:url(data:font/woff2;base64,${font}) format("woff2"); }`;
};

const layout = `<!doctype html><html lang="en"><meta charset="utf-8"><style>
  ${face("News", "newsreader")}
  ${face("News", "newsreader-italic", "italic")}
  ${face("DM", "dm-sans")}
  ${face("Mono", "ibm-plex-mono")}
  * { box-sizing:border-box }
  body { margin:0 76px; height:630px; display:grid; grid-template-rows:123px 1fr 129px;
    background:#faf9f4; color:#17202a; --blue:#183fbb }
  header, footer { display:flex; justify-content:space-between; align-items:center }
  header { border-bottom:2px solid #c6c7c4; padding-top:11px; font:500 24px Mono; letter-spacing:-.04em }
  b { font:550 53px/.9 News; letter-spacing:-.095em; padding-top:10px }
  b::after { content:""; display:inline-block; width:10px; height:10px; border-radius:50%;
    margin-left:6px; background:var(--blue) }
  main { display:flex; align-items:center; min-height:0; min-width:0; padding-top:20px }
  h1 { font:445 114px/1.06 News; letter-spacing:-.043em; word-spacing:.02em; margin:0; width:100%;
    text-wrap:balance; white-space:pre-line }
  em { font-weight:430; letter-spacing:-.035em; color:var(--blue) }
  footer { padding-bottom:12px; border-top:2px solid #17202a;
    font:510 35px DM; letter-spacing:-.035em }
  small { font:500 22px Mono; letter-spacing:.085em; text-transform:uppercase; color:var(--blue) }
</style>
<header><b>JDC</b>jdcollard.com</header>
<main><h1></h1></main>
<footer>Jean-David Collard, PhD<small></small></footer></html>`;

async function render(cards, root = ".") {
  if (fs.lstatSync(path.join(root, "images")).isSymbolicLink()) throw Error("Unexpected image directory");
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  try {
    const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, offline: true });
    await page.setContent(layout);
    for (const card of cards) {
      if (!/^images\/share-note-[a-z0-9-]+\.png$/.test(card.filename))
        throw Error("Unexpected card path");
      const size = await page.evaluate(async ({title, topic, emphasis}) => {
        const heading = document.querySelector("h1");
        heading.textContent = title;
        if (emphasis) {
          const last = document.createElement("em");
          last.textContent = emphasis;
          heading.replaceChildren(title.slice(0, -emphasis.length).trimEnd() + "\n", last);
        }
        document.querySelector("small").textContent = topic;
        await Promise.all([...document.fonts].map(font => font.load()));
        await document.fonts.ready;
        const footer = document.querySelector("footer");
        if (footer.scrollWidth > footer.clientWidth || footer.lastElementChild.offsetHeight > 50)
          throw Error("Topic too long: " + topic);
        for (let px = 114; px >= 54; px -= 2) {
          heading.style.fontSize = px + "px";
          if (heading.scrollWidth <= heading.clientWidth && heading.offsetHeight <= 284) return px;
        }
        throw Error("Check title layout: " + title);
      }, card);
      const png = await page.screenshot();
      fs.writeFileSync(path.join(root, card.filename), png, { flag: "wx" });
      console.log(card.filename, size + "px");
    }
  } finally {
    await browser.close();
  }
}

module.exports = { render };
if (require.main === module) {
  render(JSON.parse(fs.readFileSync(0, "utf8"))).catch(error => {
    console.error(error);
    process.exitCode = 1;
  });
}

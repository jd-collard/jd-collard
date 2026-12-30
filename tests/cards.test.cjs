const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { render } = require("../_sitegen/cards.cjs");

test("render distinct title cards offline and reject a title that cannot fit", async t => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "jdc-cards-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  fs.mkdirSync(path.join(root, "images"));
  const first = { title: "Design & AI", topic: "Systems", filename: "images/share-note-one.png" };
  const second = { ...first, title: "Learning with AI", emphasis: "with AI", filename: "images/share-note-two.png" };
  const long = { ...first, title: "W".repeat(120), filename: "images/share-note-long.png" };

  await assert.rejects(render([first, second, long], root), /Check title layout/);
  assert.ok(!fs.existsSync(path.join(root, long.filename)));
  const [a, b] = [first, second].map(card => {
    const png = fs.readFileSync(path.join(root, card.filename));
    assert.equal(png.toString("ascii", 1, 4), "PNG");
    assert.equal(png.readUInt32BE(16), 1200);
    assert.equal(png.readUInt32BE(20), 630);
    return png;
  });
  assert.ok(!a.equals(b));
});

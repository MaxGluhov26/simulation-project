// Rebuild presentation/queuechella-slides.pdf from presentation/index.html.
// Needs Node and Playwright:  node scripts/export_deck_pdf.js
const path = require("path");
const { chromium } = require("playwright");

(async () => {
  const root = path.resolve(__dirname, "..");
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
  await page.goto("file://" + path.join(root, "presentation", "index.html"));
  await page.addStyleTag({ content: "#bar, #hint { display: none !important; }" });
  await page.screenshot();                       // let fonts and charts settle
  const count = await page.locator("section.slide").count();
  const shots = [];
  for (let i = 0; i < count; i++) {
    await page.waitForTimeout(600);
    shots.push((await page.screenshot({ type: "jpeg", quality: 92 })).toString("base64"));
    await page.keyboard.press("ArrowRight");
  }
  const sheet = await browser.newPage();
  await sheet.setContent("<style>@page{size:1600px 900px;margin:0}body{margin:0}img{display:block;width:1600px;height:900px}</style>" +
    shots.map(s => `<img src="data:image/jpeg;base64,${s}">`).join(""));
  await sheet.pdf({ path: path.join(root, "presentation", "queuechella-slides.pdf"), preferCSSPageSize: true, printBackground: true });
  await browser.close();
})();

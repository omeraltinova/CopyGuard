import { chromium } from "playwright";
import { PNG } from "pngjs";
import { PDFDocument } from "pdf-lib";
import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const projectRoot = path.resolve(__dirname, "..", "..");
const presentationDir = path.join(projectRoot, "materials", "presentations", "copyguard-ai");
const htmlPath = path.join(presentationDir, "copyguard-ai-sunumu.html");
const pdfPath = path.join(presentationDir, "copyguard-ai-sunumu.pdf");

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({
  viewport: { width: 1600, height: 900 },
  deviceScaleFactor: 2,
});

const fileUrl = `file:///${htmlPath.replace(/\\/g, "/")}?export=1`;
await page.goto(fileUrl, { waitUntil: "networkidle" });

const slideCount = await page.locator(".slide").count();
const pdf = await PDFDocument.create();

for (let index = 0; index < slideCount; index += 1) {
  await page.evaluate((slideIndex) => {
    const slides = Array.from(document.querySelectorAll(".slide"));
    slides.forEach((slide, i) => {
      const active = i === slideIndex;
      slide.classList.toggle("active", active);
      slide.setAttribute("aria-hidden", active ? "false" : "true");
    });
  }, index);

  const slide = page.locator(".slide").nth(index);
  await slide.scrollIntoViewIfNeeded();
  const pngBuffer = await slide.screenshot({ type: "png" });
  const png = PNG.sync.read(pngBuffer);
  const pdfPage = pdf.addPage([png.width, png.height]);
  const image = await pdf.embedPng(pngBuffer);
  pdfPage.drawImage(image, { x: 0, y: 0, width: png.width, height: png.height });
}

await browser.close();

const bytes = await pdf.save();
await fs.writeFile(pdfPath, bytes);

console.log(`PDF exported to ${pdfPath}`);

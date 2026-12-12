const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const baseUrl = process.env.MF_UI_BASE_URL || "http://127.0.0.1:5099";
const username = process.env.MF_UI_USERNAME;
const password = process.env.MF_UI_PASSWORD;
const sessionCookie = process.env.MF_UI_SESSION_COOKIE;
const htmlFile = process.env.MF_UI_HTML_FILE;
const outputDirectory = path.resolve("outputs/approved-ui-live");

if (!htmlFile && !sessionCookie && (!username || !password)) {
  throw new Error("MF_UI_SESSION_COOKIE or MF_UI_USERNAME and MF_UI_PASSWORD are required.");
}

const routes = [
  ["dashboard", "/"],
  ["start-investigation", "/investigations/start"],
  ["cases", "/cases-and-incidents"],
  ["ai-analysis", "/investigations/current?tab=ai"],
  ["forensic-tools", "/forensic-tools"],
  ["reports", "/investigations/current?tab=report"],
];
const requestedRouteNames = new Set(
  (process.env.MF_UI_ROUTES || "")
    .split(",")
    .map((value) => value.trim())
    .filter(Boolean),
);
const selectedRoutes = requestedRouteNames.size
  ? routes.filter(([name]) => requestedRouteNames.has(name))
  : routes;

function overlaps(a, b) {
  return a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;
}

(async () => {
  fs.mkdirSync(outputDirectory, { recursive: true });
  const browser = await chromium.launch({ headless: true, channel: "msedge" });
  const page = await browser.newPage({ viewport: { width: 1536, height: 864 }, deviceScaleFactor: 1 });
  const javascriptErrors = [];
  page.on("pageerror", (error) => javascriptErrors.push(error.message));

  if (htmlFile) {
    await page.goto(pathToFileURL(path.resolve(htmlFile)).href, { waitUntil: "load" });
  } else if (sessionCookie) {
    await page.context().addCookies([{ name: "session", value: sessionCookie, url: baseUrl }]);
  } else {
    await page.goto(`${baseUrl}/login?next=/`, { waitUntil: "networkidle" });
    await page.locator("[name=username]").fill(username);
    await page.locator("[name=password]").fill(password);
    await Promise.all([
      page.waitForURL((url) => !url.pathname.startsWith("/login")),
      page.locator("button[type=submit],input[type=submit]").first().click(),
    ]);
  }

  const results = [];
  for (const [name, route] of selectedRoutes) {
    const response = htmlFile ? null : await page.goto(`${baseUrl}${route}`, { waitUntil: "networkidle" });
    const geometry = await page.evaluate(() => {
      const rect = (element) => {
        if (!element) return null;
        const value = element.getBoundingClientRect();
        return {
          left: value.left,
          top: value.top,
          right: value.right,
          bottom: value.bottom,
          width: value.width,
          height: value.height,
        };
      };
      const header = rect(document.querySelector(".mf-header"));
      const search = rect(document.querySelector(".mf-search"));
      const sidebarElement = document.querySelector(".mf-sidebar");
      const sidebar = rect(sidebarElement);
      const main = rect(document.querySelector("main"));
      const title = rect(document.querySelector(".page-header h1,.hero-copy h1"));
      const cards = [...document.querySelectorAll(".detail-card,.mf-panel,.mf-metric,.report-readiness-grid article,.forensic-tool-reference-grid article")]
        .filter((element) => {
          const style = getComputedStyle(element);
          return style.display !== "none" && style.visibility !== "hidden";
        })
        .map((element, index) => ({ index, className: element.className, rect: rect(element) }));
      return {
        url: location.href,
        bodyClass: document.body.className,
        viewport: { width: innerWidth, height: innerHeight },
        document: {
          clientWidth: document.documentElement.clientWidth,
          scrollWidth: document.documentElement.scrollWidth,
          scrollHeight: document.documentElement.scrollHeight,
        },
        header,
        search,
        sidebar,
        sidebarClientWidth: sidebarElement?.clientWidth || 0,
        sidebarScrollWidth: sidebarElement?.scrollWidth || 0,
        main,
        title,
        titleSearchOverlap: Boolean(title && search && title.left < search.right && title.right > search.left && title.top < search.bottom && title.bottom > search.top),
        titleHeaderOverlap: Boolean(title && header && title.left < header.right && title.right > header.left && title.top < header.bottom && title.bottom > header.top),
        cards,
      };
    });
    const cardOverlaps = [];
    for (let i = 0; i < geometry.cards.length; i += 1) {
      for (let j = i + 1; j < geometry.cards.length; j += 1) {
        if (overlaps(geometry.cards[i].rect, geometry.cards[j].rect)) {
          cardOverlaps.push([geometry.cards[i].index, geometry.cards[j].index]);
        }
      }
    }
    const result = {
      name,
      status: response?.status() || null,
      ...geometry,
      horizontalOverflow: geometry.document.scrollWidth > geometry.document.clientWidth,
      sidebarOverflow: geometry.sidebarScrollWidth > geometry.sidebarClientWidth,
      cardOverlaps,
    };
    await page.screenshot({ path: path.join(outputDirectory, `${name}-1536x864.png`), fullPage: false });
    if (name === "dashboard") {
      await page.locator(".sidebar-collapse-toggle").click();
      await page.waitForTimeout(500);
      result.expanded = await page.evaluate(() => {
        const rect = (selector) => {
          const element = document.querySelector(selector);
          if (!element) return null;
          const value = element.getBoundingClientRect();
          return { left: value.left, top: value.top, right: value.right, bottom: value.bottom, width: value.width, height: value.height };
        };
        const sidebarElement = document.querySelector(".mf-sidebar");
        return {
          bodyClass: document.body.className,
          sidebar: rect(".mf-sidebar"),
          main: rect("main"),
          header: rect(".mf-header"),
          search: rect(".mf-search"),
          title: rect(".hero-copy h1"),
          heart: rect(".heart-art"),
          horizontalOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
          sidebarOverflow: sidebarElement.scrollWidth > sidebarElement.clientWidth,
        };
      });
      result.expanded.sidebarCoversContent = result.expanded.sidebar.right > result.expanded.main.left;
      await page.screenshot({ path: path.join(outputDirectory, `${name}-expanded-1536x864.png`), fullPage: false });
      await page.locator(".sidebar-collapse-toggle").click();
      await page.waitForTimeout(500);
    }
    results.push(result);
  }

  const report = { generatedAt: new Date().toISOString(), javascriptErrors, results };
  fs.writeFileSync(path.join(outputDirectory, "geometry.json"), JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report, null, 2));
  await browser.close();
})().catch((error) => {
  console.error(error.stack || error.message);
  process.exit(1);
});

/**
 * End-to-end UI walkthrough used for verification and presentation screenshots.
 * Requires the built frontend served by FastAPI at http://127.0.0.1:8000.
 * Run from frontend/:  node scripts/e2e_demo.mjs
 */
import { chromium } from "playwright-core";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BASE_URL = process.env.DEMO_BASE_URL ?? "http://127.0.0.1:8000";
const SCREENSHOT_DIR = path.resolve(__dirname, "../../presentation/screenshots");
const QA_DIR = path.resolve(__dirname, "../../docs/screenshots");
fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
fs.mkdirSync(QA_DIR, { recursive: true });

const EDGE_PATHS = [
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
];
const executablePath = EDGE_PATHS.find((candidate) => fs.existsSync(candidate));
if (!executablePath) throw new Error("No supported local browser found for Playwright.");

const browser = await chromium.launch({ executablePath, headless: true });
const context = await browser.newContext({
  viewport: { width: 1440, height: 950 },
  deviceScaleFactor: 2,
  locale: "en-GB",
});
const page = await context.newPage();

const consoleErrors = [];
const pageErrors = [];
page.on("console", (message) => {
  if (message.type() === "error") consoleErrors.push(message.text());
});
page.on("pageerror", (error) => pageErrors.push(String(error)));

const results = [];
function pass(name, extra = "") {
  results.push({ name, status: "passed" });
  console.log(`  PASS  ${name}${extra ? ` — ${extra}` : ""}`);
}
async function shot(name, { fullPage = false } = {}) {
  await page.screenshot({ path: path.join(SCREENSHOT_DIR, `${name}.png`), fullPage });
}

async function nav(label) {
  await page.locator("aside").getByRole("link", { name: label }).click();
  await page.waitForLoadState("networkidle");
}

async function runScenario(code, expectedText) {
  await page.getByRole("button", { name: new RegExp(`^Run scenario ${code}:`) }).click();
  await page.waitForURL(/\/workflows\/[0-9a-f-]+$/, { timeout: 30000 });
  await page.getByRole("heading", { level: 1 }).waitFor();
  await page.getByText(expectedText).first().waitFor({ timeout: 15000 });
  await page.waitForLoadState("networkidle");
}

console.log("Starting end-to-end UI walkthrough against", BASE_URL);
await page.goto(BASE_URL, { waitUntil: "networkidle" });
await page.getByRole("heading", { name: "Workflow assurance", level: 1 }).waitFor();
pass("Overview loads with an empty or existing demo dataset");
await shot("00-overview-start");

// Scenario A: verified workflow
await runScenario("A", "Requirements satisfied");
const workflowAUrl = page.url();
if (!(await page.getByText("All 8 applicable checks passed").first().isVisible())) {
  throw new Error("Scenario A did not report all 8 applicable checks as passing.");
}
pass("Scenario A executes through the UI and is verified");
await page.screenshot({ path: path.join(QA_DIR, "qa-workflow-a.png") });

// Scenario B from the overview
await nav(/^Overview/);
await runScenario("B", "open assurance exception");
await page.locator('a:has-text("Review first finding")').click();
await page.waitForURL(/\/findings\/[0-9a-f-]+$/);
await page.getByRole("heading", { name: /Missing mandatory document: police_report/ }).waitFor();
await page.getByText("Supporting evidence (5)").waitFor();
pass("Scenario B creates a deterministic missing-document finding with evidence");
await page.screenshot({ path: path.join(QA_DIR, "qa-finding-b.png"), fullPage: true });

// Scenario C from the overview
await nav(/^Overview/);
await runScenario("C", "open assurance exception");
await page.getByRole("heading", { name: "Conflicting incident accounts" }).waitFor();
const checksSummary = await page.getByText(/8 checks · 7 passed · 1 failed/).first().isVisible();
if (!checksSummary) throw new Error("Scenario C should show 7 passed and 1 failed check.");
pass("Scenario C passes all deterministic rules and fails only the semantic check");
await page.waitForTimeout(250);
await shot("workflow-c");
await page.screenshot({ path: path.join(QA_DIR, "qa-workflow-c.png"), fullPage: true });

await page.locator('a:has-text("Inspect finding, evidence and review")').first().click();
await page.waitForURL(/\/findings\/[0-9a-f-]+$/);
await page.getByRole("heading", { name: "Conflicting incident accounts across claim documents" }).waitFor();
await page.getByText("Supporting evidence (2)").waitFor();
await page.getByText("doc-repair-invoice-narrative").first().waitFor();
await page.waitForTimeout(250);
await shot("finding-c");
await page.screenshot({ path: path.join(QA_DIR, "qa-finding-c.png"), fullPage: true });
pass("Semantic finding shows two grounded evidence excerpts and heuristic label");

// Resolve the semantic finding as the claims reviewer.
await page.locator("#review-note").fill(
  "Reviewed the repair shop intake note against the insured's account. The two descriptions of how the vehicle was damaged conflict. Referred to the claims lead for evidence follow-up before any payment decision.",
);
await page.getByRole("button", { name: "Resolve finding", exact: true }).click();
await page.getByText("Review action recorded").waitFor({ timeout: 15000 });
await page.getByText("Closed with exceptions").first().waitFor();
await page.waitForTimeout(250);
await shot("finding-c-resolved");
pass("Reviewer resolves the finding; workflow becomes closed with exceptions");

await page.getByRole("link", { name: "Open workflow" }).click();
await page.waitForURL(/\/workflows\/[0-9a-f-]+$/);
await page.getByText("Exceptions were addressed, but the workflow is not verified").waitFor();
await page.getByText("Workflow audit history").first().waitFor();
pass("Workflow detail reflects resolution without relabelling it as verified");
await page.screenshot({ path: path.join(QA_DIR, "qa-workflow-c-resolved.png"), fullPage: true });

// Scenario D
await nav(/^Overview/);
await runScenario("D", "open assurance exceptions need a human decision");
await page.getByRole("heading", { name: "Findings (5)" }).waitFor();
await page.waitForTimeout(250);
await shot("workflow-d");
await page.screenshot({ path: path.join(QA_DIR, "qa-workflow-d.png"), fullPage: true });
pass("Scenario D produces five deterministic findings for compounding control failures");

// Review queue
await nav(/^Review queue/);
await page.getByRole("heading", { name: "Review queue", level: 1 }).waitFor();
await page.waitForLoadState("networkidle");
const rowCount = await page.locator("table tbody tr").count();
if (rowCount !== 6) throw new Error(`Expected 6 active findings in the review queue, found ${rowCount}.`);
await page.getByRole("button", { name: "Refresh" }).click();
await page.waitForLoadState("networkidle");
await page.waitForTimeout(200);
await shot("review-queue");
pass("Review queue shows six active findings", `${rowCount} rows`);

// Audit trail
await nav(/^Audit trail/);
await page.getByRole("heading", { name: "Audit trail", level: 1 }).waitFor();
await page.getByText("Hash chain intact").first().waitFor();
await page.getByRole("button", { name: "Verify integrity" }).click();
await page.getByText(/records verified by recomputing/).waitFor();
await page.waitForTimeout(200);
await shot("audit-trail");
pass("Audit trail verifies the hash chain");
await page.screenshot({ path: path.join(QA_DIR, "qa-audit-full.png"), fullPage: true });

// Expand first audit record to verify the metadata drawer renders.
await page.locator("table tbody tr").first().click();
await page.getByText("Integrity metadata").waitFor();
pass("Audit record expands to show details and hash metadata");

// Overview final
await nav(/^Overview/);
await page.getByText("1 of 4 evaluated, completed workflows").waitFor();
await page.waitForLoadState("networkidle");
await page.waitForTimeout(250);
await shot("overview");
await page.screenshot({ path: path.join(QA_DIR, "qa-overview-full.png"), fullPage: true });
pass("Overview shows verified completion rate of 25.0% (1 of 4); the resolved semantic exception stays outside the verified count");

// Workflows page
await nav(/^Workflows/);
await page.getByRole("heading", { name: "Workflows", level: 1 }).waitFor();
await page.waitForLoadState("networkidle");
const workflowRowLocator = page.locator("table tbody tr");
await workflowRowLocator.first().waitFor({ timeout: 10000 });
const workflowRows = await workflowRowLocator.count();
if (workflowRows !== 4) throw new Error(`Expected 4 workflows, found ${workflowRows}.`);
await page.waitForTimeout(200);
await shot("workflows");
pass("Workflows page lists all four workflows", `${workflowRows} rows`);

// Mobile layout smoke check
await page.setViewportSize({ width: 390, height: 844 });
await page.goto(BASE_URL, { waitUntil: "networkidle" });
await page.getByRole("heading", { name: "Workflow assurance", level: 1 }).waitFor();
const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
if (overflow > 1) throw new Error(`Mobile viewport overflows horizontally by ${overflow}px.`);
await page.screenshot({ path: path.join(QA_DIR, "qa-overview-mobile.png"), fullPage: true });
await page.goto(workflowAUrl, { waitUntil: "networkidle" });
await page.getByRole("heading", { level: 1 }).waitFor();
const workflowOverflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
if (workflowOverflow > 1) throw new Error(`Mobile workflow view overflows horizontally by ${workflowOverflow}px.`);
await page.screenshot({ path: path.join(QA_DIR, "qa-workflow-mobile.png"), fullPage: true });
pass("Mobile viewport has no page-level horizontal overflow");

if (consoleErrors.length || pageErrors.length) {
  console.error("Console errors:", consoleErrors);
  console.error("Page errors:", pageErrors);
  throw new Error("Browser reported console or page errors during the walkthrough.");
}

await browser.close();
console.log(`\nWalkthrough complete: ${results.length} checks passed.`);
console.log(`Presentation screenshots: ${SCREENSHOT_DIR}`);
console.log(`QA screenshots: ${QA_DIR}`);

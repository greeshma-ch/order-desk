const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

async function takeScreenshots() {
  // Start dev server with mocks
  const { spawn } = require('child_process');
  
  const devServer = spawn('npm', ['run', 'dev'], {
    cwd: '/c/dev/od-frontend/frontend',
    env: { ...process.env, VITE_USE_MOCKS: 'true' },
    shell: true
  });

  // Wait for server to be ready
  await new Promise(resolve => setTimeout(resolve, 5000));
  
  const browser = await chromium.launch();
  const context = await browser.newContext();
  const page = await context.newPage();

  const widths = [1920, 1366, 390];
  const pages = [
    { name: 'owner-board', url: 'http://localhost:5173/owner' },
    { name: 'customer-tracker', url: 'http://localhost:5173/track/test-token-123' }
  ];

  const outputDir = path.join('/c/dev/od-frontend/frontend', 'screenshots');
  if (!fs.existsSync(outputDir)) {
    fs.mkdirSync(outputDir, { recursive: true });
  }

  for (const pageInfo of pages) {
    for (const width of widths) {
      await page.setViewportSize({ width, height: 1080 });
      await page.goto(pageInfo.url, { waitUntil: 'networkidle', timeout: 30000 });
      await page.waitForTimeout(1000); // Let animations settle
      
      const filename = `${pageInfo.name}-${width}px.png`;
      const filepath = path.join(outputDir, filename);
      await page.screenshot({ path: filepath, fullPage: true });
      console.log(`Saved: ${filepath}`);
    }
  }

  await browser.close();
  devServer.kill();
}

takeScreenshots().catch(console.error);

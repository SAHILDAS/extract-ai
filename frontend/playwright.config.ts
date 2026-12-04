import { defineConfig } from '@playwright/test'
import { resolve } from 'node:path'

const useRunning = process.env.EXTRACTAI_TEST_USE_RUNNING === '1'
export default defineConfig({
  testDir:'./e2e',
  fullyParallel:false,
  workers:1,
  timeout:35_000,
  use:{
    baseURL:useRunning ? 'http://127.0.0.1:5173' : 'http://127.0.0.1:5178',
    launchOptions:{executablePath:process.env.EXTRACTAI_TEST_CHROME, args:['--no-sandbox']},
  },
  webServer:useRunning ? undefined : [
    {
      command:".venv/bin/alembic upgrade head && .venv/bin/uvicorn backend.extractai.api:app --host 127.0.0.1 --port 8008",
      cwd:resolve('..'),
      env:{EXTRACTAI_DATABASE_URL:`sqlite:///${resolve('..','data',`browser-${process.pid}.sqlite3`)}`},
      url:'http://127.0.0.1:8008/api/v1/health',
      timeout:30_000,
    },
    {
      command:'npm run dev -- --port 5178 --strictPort',
      env:{EXTRACTAI_API_TARGET:'http://127.0.0.1:8008'},
      url:'http://127.0.0.1:5178',
      timeout:30_000,
    },
  ],
})

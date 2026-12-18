const { spawn, spawnSync } = require("child_process");
const fs = require("fs");
const net = require("net");
const os = require("os");
const path = require("path");

const REPO = path.resolve(__dirname, "../..");
const PYTHON = path.join(REPO, ".venv/bin/python");

function getFreePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      server.close(() => resolve(port));
    });
  });
}

async function startApp(options = {}) {
  const home = options.home || fs.mkdtempSync(path.join(os.tmpdir(), "d2ml-e2e-"));
  if (!options.skipFakeDota) {
    const fakeOptions = {
      ignoreWorkshopPrompt: options.ignoreWorkshopPrompt !== false,
      ...(options.fakeOptions || {}),
    };
    const result = spawnSync(PYTHON, [path.join(__dirname, "fake_dota.py"), home, JSON.stringify(fakeOptions)], {
      cwd: REPO,
      encoding: "utf8",
    });
    if (result.status !== 0) {
      throw new Error(`fake_dota.py failed: ${result.stdout}\n${result.stderr}`);
    }
  }
  if (options.beforeStart) {
    options.beforeStart(home);
  }
  const port = options.port || (await getFreePort());
  const offline = options.offline !== false;
  const env = {
    ...process.env,
    D2ML_HOME: home,
    D2ML_DISABLE_STEAM: "1",
    D2ML_NO_DIALOGS: "1",
    ...(options.env || {}),
  };
  if (offline) {
    env.HTTP_PROXY = "http://127.0.0.1:9";
    env.HTTPS_PROXY = "http://127.0.0.1:9";
    env.http_proxy = "http://127.0.0.1:9";
    env.https_proxy = "http://127.0.0.1:9";
    env.NO_PROXY = "127.0.0.1,localhost";
    env.no_proxy = "127.0.0.1,localhost";
  }
  const child = spawn(PYTHON, ["-m", "minify_linux", "--host", "--no-window", "--port", String(port)], {
    cwd: REPO,
    env,
    stdio: ["ignore", "pipe", "pipe"],
  });
  let output = "";
  const url = `http://127.0.0.1:${port}/index.html`;
  await new Promise((resolve, reject) => {
    let settled = false;
    const timer = setTimeout(() => {
      if (!settled) {
        settled = true;
        reject(new Error(`server start timed out:\n${output}`));
      }
    }, 25000);
    const onData = (chunk) => {
      output += chunk.toString();
      if (!settled && output.includes("UI available at:")) {
        settled = true;
        clearTimeout(timer);
        resolve();
      }
    };
    child.stdout.on("data", onData);
    child.stderr.on("data", onData);
    child.on("exit", (code) => {
      if (!settled) {
        settled = true;
        clearTimeout(timer);
        reject(new Error(`server exited with code ${code}:\n${output}`));
      }
    });
  });
  return {
    url,
    home,
    port,
    fakeSteam: path.join(home, "fake_steam"),
    gameDir: path.join(home, "fake_steam", "steamapps", "common", "dota 2 beta", "game"),
    output: () => output,
    async stop() {
      child.kill("SIGTERM");
      await new Promise((resolve) => setTimeout(resolve, 200));
      try {
        child.kill("SIGKILL");
      } catch (_error) {}
      if (!options.keepHome) {
        fs.rmSync(home, { recursive: true, force: true });
      }
    },
  };
}

function inspectPak(pakPath) {
  const result = spawnSync(
    PYTHON,
    [path.join(__dirname, "inspect_pak.py"), pakPath, path.join(REPO, "minify_linux/assets/bin/blank-files")],
    { cwd: REPO, encoding: "utf8" }
  );
  if (result.status !== 0) {
    throw new Error(`inspect_pak.py failed: ${result.stdout}\n${result.stderr}`);
  }
  return JSON.parse(result.stdout);
}

module.exports = { REPO, PYTHON, startApp, inspectPak };

import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { once } from 'node:events';
import { createServer } from 'node:http';
import { join } from 'node:path';
import { it } from 'node:test';
import { promisify } from 'node:util';

it('stops before measuring when the benchmark port is already in use', async () => {
  const requests: string[] = [];
  const otherServer = createServer((req, res) => {
    requests.push(req.url || '');
    res.end('ok');
  });
  otherServer.listen(0);
  try {
    await once(otherServer, 'listening');
    const address = otherServer.address();
    assert(address && typeof address === 'object');
    const root = join(__dirname, '../..');
    await assert.rejects(
      promisify(execFile)(
        process.execPath,
        ['--require', 'ts-node/register', 'tests/bench/run.ts'],
        {
          cwd: root,
          env: {
            ...process.env,
            PORT: String(address.port),
            TS_NODE_PROJECT: 'tsconfig.bench.json',
            WRK_PATH: join(root, 'missing-wrk-for-test')
          },
          timeout: 20_000
        }
      ),
      { code: 1, stderr: /EADDRINUSE/ }
    );
    assert.deepEqual(requests, []);
  } finally {
    otherServer.close();
  }
});

#!/usr/bin/env node
// Publishes the site from this machine: runs every check, then force-pushes dist/ to the gh-pages branch,
// which GitHub Pages serves at https://mixocreative.github.io/mixo-k9/. Usage: npm run deploy.
// Why not GitHub Actions: the owner's rule (DECISIONS D-CI-1) — Actions minutes run out, so no workflow runs.
// Trap: only a clean tree is deployed, so the live site is always one named commit of main.
import { execSync } from 'node:child_process';
import { cpSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';

const run = (cmd, cwd) => execSync(cmd, { cwd, stdio: 'inherit' });
const read = (cmd) => execSync(cmd, { encoding: 'utf8' }).trim();

if (read('git status --porcelain')) {
  console.error('deploy: the working tree has changes. Commit them first; the site must match a commit.');
  process.exit(1);
}
const sha = read('git rev-parse --short HEAD');
const origin = read('git remote get-url origin');

// The same checks a CI run would do. Any failure throws and stops the deploy before anything is pushed.
run('npm run build');
run('npm test');
run('npm run test:slow'); // every pose at every fit corner, exported: too slow for every push, not for a release
run('npm run guard');
run('npm run walk');

// A throwaway one-commit repo holding only dist/; gh-pages history is not kept (each deploy replaces it).
const out = '.tmp/deploy';
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
cpSync('dist', out, { recursive: true });
writeFileSync(`${out}/.nojekyll`, ''); // serve files as built; no Jekyll pass
run('git init -q -b gh-pages', out);
run('git add -A', out);
run(`git -c core.autocrlf=false commit -q -m "Deploy ${sha}"`, out);
run(`git push -q -f ${origin} gh-pages`, out);
rmSync(out, { recursive: true, force: true });
console.log(`deploy: ${sha} pushed to gh-pages; live at https://mixocreative.github.io/mixo-k9/ in about a minute.`);

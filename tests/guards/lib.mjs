// Shared helpers for the guards: list files under a folder, blank out comments, print findings and exit.
import { existsSync, readdirSync, statSync } from 'node:fs';
import path from 'node:path';

/** Every file under `dir` (recursive) whose name ends in one of `exts`; [] if the folder does not exist. */
export function listFiles(dir, exts) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir, { recursive: true })
    .map((entry) => path.join(dir, String(entry)).replaceAll('\\', '/'))
    .filter((file) => statSync(file).isFile() && exts.some((ext) => file.endsWith(ext)));
}

/**
 * Replaces comments with spaces, keeping every newline so line numbers still match the file.
 * Trap: `//` also appears inside URLs ("https://..."); only a `//` at line start or after a space is a comment.
 */
export function stripComments(text) {
  const blank = (match) => match.replace(/[^\n]/g, ' ');
  return text.replace(/\/\*[\s\S]*?\*\//g, blank).replace(/(^|\s)\/\/[^\n]*/g, blank);
}

/** 1-based line number of a character offset. */
export const lineOf = (text, index) => text.slice(0, index).split('\n').length;

/** Prints each problem and the one-line total every guard ends with, then exits 1 if there was any. */
export function report(name, problems) {
  for (const problem of problems) console.log(problem);
  console.log(`${name}: ${problems.length} problem(s)`);
  process.exit(problems.length ? 1 : 0);
}

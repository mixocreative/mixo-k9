// Draws the mixoK9 wordmark in the header. The shape comes from public/wordmark.svg (generated; see
// tools/make-wordmark.mjs), the colour from --brand via .app-logo.
export function Wordmark() {
  return (
    <span className="app-logo">
      <span className="wordmark" role="img" aria-label="mixoK9" data-ui="shell.wordmark" />
    </span>
  );
}

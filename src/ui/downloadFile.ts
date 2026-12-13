// Hands a file to the browser as a download. The app's only output: nothing is ever sent anywhere (D-OUTPUT-1).

/** Input: the file's name, its bytes or text, its media type. Side effect: the browser saves or offers the file. */
export function downloadFile(name: string, content: ArrayBuffer | string, mediaType: string): void {
  const url = URL.createObjectURL(new Blob([content], { type: mediaType }));
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  // Trap: revoking at once cancels the download in some browsers; the click only starts it.
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

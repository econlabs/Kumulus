/** Saving a file from the browser (Download my work, the log as CSV): a temporary link; nothing leaves the browser. */

/** Save a blob under a file name. */
export function saveFile(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

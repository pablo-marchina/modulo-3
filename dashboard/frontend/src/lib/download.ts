/** Saves text as a file through the browser, without leaving the page. */
export function downloadText(filename: string, content: string, mimeType: string): void {
  // The byte order mark lets spreadsheet software read accented names (Amapá, Pará) as UTF-8.
  const blob = new Blob(["﻿", content], { type: `${mimeType};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  // Revoke after the click has been handled, so the browser has started reading the blob.
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

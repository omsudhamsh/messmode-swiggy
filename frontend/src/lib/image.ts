const MAX_DIMENSION = 1600;
const JPEG_QUALITY = 0.82;
export const MAX_PHOTOS = 7;
export const MAX_PHOTO_BYTES = 8 * 1024 * 1024;

export interface PreparedPhoto {
  /** Compressed blob to upload (falls back to the original file). */
  blob: Blob;
  /** Object URL for the on-screen preview. */
  previewUrl: string;
  name: string;
  bytes: number;
}

function canBrowserDecode(type: string): boolean {
  return /^image\/(jpeg|jpg|png|webp)$/i.test(type);
}

/**
 * Downscale camera photos to <=1600px JPEG before upload so campus wifi stays quick.
 * HEIC or anything the browser can't decode goes through untouched (the API compresses too).
 */
export async function preparePhoto(file: File): Promise<PreparedPhoto> {
  const fallback = (): PreparedPhoto => ({
    blob: file,
    previewUrl: URL.createObjectURL(file),
    name: file.name || "menu.jpg",
    bytes: file.size,
  });
  if (!canBrowserDecode(file.type) || typeof document === "undefined") return fallback();

  try {
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, MAX_DIMENSION / Math.max(bitmap.width, bitmap.height));
    const width = Math.max(1, Math.round(bitmap.width * scale));
    const height = Math.max(1, Math.round(bitmap.height * scale));
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      bitmap.close();
      return fallback();
    }
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, width, height);
    ctx.drawImage(bitmap, 0, 0, width, height);
    bitmap.close();
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", JPEG_QUALITY));
    if (!blob || blob.size === 0) return fallback();
    // Keep the original if compression made it bigger (tiny screenshots, already-optimised JPEGs).
    if (blob.size >= file.size) return fallback();
    const baseName = (file.name || "menu").replace(/\.[a-z0-9]+$/i, "");
    return {
      blob,
      previewUrl: URL.createObjectURL(blob),
      name: `${baseName}.jpg`,
      bytes: blob.size,
    };
  } catch {
    return fallback();
  }
}

export function revokePhoto(photo: PreparedPhoto): void {
  try {
    URL.revokeObjectURL(photo.previewUrl);
  } catch {
    // already revoked
  }
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

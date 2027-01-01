/** 올리기 전에 브라우저에서 사진을 줄인다. 캔버스에 다시 그리므로 위치정보(EXIF)도 사라진다. */
const MAX_EDGE = 1600;
const TARGET_BYTES = 300 * 1024;
const MAX_SOURCE_BYTES = 50 * 1024 * 1024;
export const PHOTO_ACCEPT = "image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif";

/** message를 그대로 화면에 보여준다. */
export class PhotoError extends Error {}

const HEIC_BRANDS = ["heic", "heix", "heim", "heis", "hevc", "hevx", "mif1", "msf1"];

/** 확장자나 type은 비어 있거나 틀릴 수 있어 파일 앞부분으로 형식을 판단한다. */
async function detect(file: Blob): Promise<"heic" | "normal" | null> {
  const bytes = new Uint8Array(await file.slice(0, 12).arrayBuffer());
  const text = (from: number, to: number) => String.fromCharCode(...bytes.slice(from, to));
  if (bytes[0] === 0xff && bytes[1] === 0xd8) return "normal";
  if (text(1, 4) === "PNG" || (text(0, 4) === "RIFF" && text(8, 12) === "WEBP")) return "normal";
  if (text(4, 8) === "ftyp" && HEIC_BRANDS.includes(text(8, 12))) return "heic";
  return null;
}

async function decodeHeic(file: Blob): Promise<ImageBitmap> {
  try {
    return await createImageBitmap(file); // 아이폰과 맥의 Safari는 바로 읽는다.
  } catch {
    // 다른 브라우저는 변환기가 필요하다. 커서 HEIC를 골랐을 때만 내려받는다.
  }
  try {
    const { heicTo } = await import("heic-to");
    return await createImageBitmap(await heicTo({ blob: file, type: "image/jpeg", quality: 0.95 }));
  } catch {
    throw new PhotoError("아이폰 HEIC 사진을 이 브라우저에서 변환하지 못했어요. 인터넷 연결을 확인하거나, 사진을 JPG로 저장해 다시 골라 주세요. 아이폰 설정 › 카메라 › 포맷에서 ‘높은 호환성’을 고르면 앞으로 JPG로 찍혀요.");
  }
}

function draw(bitmap: ImageBitmap, edge: number): HTMLCanvasElement {
  const scale = Math.min(1, edge / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(bitmap.width * scale));
  canvas.height = Math.max(1, Math.round(bitmap.height * scale));
  const context = canvas.getContext("2d")!;
  context.fillStyle = "#fff"; // JPEG에서는 투명한 곳이 검게 변한다.
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.imageSmoothingQuality = "high";
  context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  return canvas;
}

const encode = (canvas: HTMLCanvasElement, type: string, quality: number) =>
  new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, type, quality));

/** 긴 변 1600px, 약 300KB 이하로 줄인 새 파일을 만든다. 안 되면 PhotoError를 던진다. */
export async function preparePhoto(file: File): Promise<File> {
  if (file.size > MAX_SOURCE_BYTES) throw new PhotoError("50MB 이하 사진을 선택해 주세요.");
  const kind = await detect(file).catch(() => null);
  if (!kind) throw new PhotoError("JPG, PNG, WebP, HEIC 사진만 올릴 수 있어요.");
  const broken = new PhotoError("사진을 읽지 못했어요. 파일이 손상됐을 수 있으니 다른 사진을 골라 주세요.");
  const bitmap = kind === "heic" ? await decodeHeic(file) : await createImageBitmap(file).catch(() => Promise.reject(broken));
  try {
    let type = "image/webp";
    let best: Blob | null = null;
    for (const edge of [MAX_EDGE, 1280, 1024]) {
      const canvas = draw(bitmap, edge);
      for (const quality of [0.82, 0.72, 0.62, 0.52]) {
        let blob = await encode(canvas, type, quality);
        if (blob && blob.type !== type) {
          type = "image/jpeg"; // Safari는 WebP로 저장하지 못하고 PNG를 준다.
          blob = await encode(canvas, type, quality);
        }
        if (!blob) throw broken;
        best = blob;
        if (blob.size <= TARGET_BYTES) break;
      }
      if (best!.size <= TARGET_BYTES) break;
    }
    return new File([best!], type === "image/webp" ? "photo.webp" : "photo.jpg", { type });
  } finally {
    bitmap.close();
  }
}

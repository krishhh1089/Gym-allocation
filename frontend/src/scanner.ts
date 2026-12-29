import { BrowserQRCodeReader } from "@zxing/browser";

// The pass endpoint issues 32 random bytes as unpadded URL-safe Base64.
export const isPass = (value: string) => /^[A-Za-z0-9_-]{43}$/.test(value);
export function startScanner(
  video: HTMLVideoElement,
  accept: (token: string) => void,
  error: (message: string) => void,
  open = () => navigator.mediaDevices.getUserMedia({
    audio: false, video: { facingMode: { ideal: "environment" } }
  }),
) {
  let stream: MediaStream | undefined;
  let controls: { stop(): void } | undefined;
  let closed = false;
  const stop = () => {
    closed = true;
    const reader = controls;
    controls = undefined;
    reader?.stop();
    stream?.getTracks().forEach(track => track.stop());
    video.srcObject = null;
  };
  async function begin() {
    try {
      stream = await open();
      if (closed) return stop();
      controls = await new BrowserQRCodeReader().decodeFromStream(stream, video, result => {
        if (!result || closed) return;
        const value = result.getText();
        if (!isPass(value)) return error("This QR code is not a GymSlot pass. Try another.");
        stop();
        accept(value);
      });
      if (closed) stop();
    } catch (e) {
      if (closed) return;
      stop();
      const name = e instanceof DOMException ? e.name : "";
      error(name === "NotAllowedError" ? "Camera permission denied. Allow access or use manual check-in." :
        name === "NotFoundError" ? "No camera detected. Use manual check-in." :
        "Camera unavailable. Check HTTPS and close other camera apps.");
    }
  }
  void begin();
  return stop;
}

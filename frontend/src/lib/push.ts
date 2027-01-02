import { serverRequest } from "./api";
import { ApiError } from "./errors";

type PushSettings = { reminder: boolean; partner: boolean };
/** publicKey가 null이면 이 기기나 서버에서 알림을 쓸 수 없다. */
export type PushState = PushSettings & { publicKey: string | null };

const OFF: PushSettings = { reminder: false, partner: false };
const supported = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;

/** 아이폰과 아이패드는 홈 화면에 추가한 앱에서만 알림을 받을 수 있다. */
export function needsHomeScreen(): boolean {
  // 아이패드는 자신을 맥이라고 알려서 터치가 되는지도 본다.
  const apple = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
  return apple && !window.matchMedia("(display-mode: standalone)").matches;
}

async function currentSubscription(): Promise<PushSubscription | null> {
  if (!supported()) return null;
  return (await (await navigator.serviceWorker.getRegistration())?.pushManager.getSubscription()) ?? null;
}

export async function loadPush(): Promise<PushState> {
  if (!supported()) return { ...OFF, publicKey: null };
  const [{ public_key: publicKey }, subscription] = await Promise.all([
    serverRequest<{ public_key: string | null }>("GET", "/api/push"),
    currentSubscription(),
  ]);
  if (!subscription || Notification.permission !== "granted") return { ...OFF, publicKey };
  return { ...(await serverRequest<PushSettings>("POST", "/api/push/status", { endpoint: subscription.endpoint })), publicKey };
}

const send = (subscription: PushSubscription, { reminder, partner }: PushSettings) =>
  serverRequest("PUT", "/api/push", { endpoint: subscription.endpoint, keys: subscription.toJSON().keys, reminder, partner });

export async function savePush(state: PushState): Promise<void> {
  if (!state.reminder && !state.partner) {
    const subscription = await currentSubscription();
    if (!subscription) return;
    await send(subscription, state);
    await subscription.unsubscribe();
    return;
  }
  // 권한은 버튼을 누른 직후에만 물을 수 있어 다른 일보다 먼저 한다.
  if ((await Notification.requestPermission()) !== "granted") {
    throw new ApiError(0, "PUSH_DENIED", "알림이 막혀 있어요. 기기 설정에서 Ourlog 알림을 허용해 주세요.");
  }
  let subscription: PushSubscription;
  try {
    await navigator.serviceWorker.register("/sw.js");
    const { pushManager } = await navigator.serviceWorker.ready;
    subscription = (await pushManager.getSubscription()) ?? (await pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: state.publicKey! }));
  } catch {
    throw new ApiError(0, "PUSH_FAILED", "알림을 켜지 못했어요. 잠시 후 다시 시도해 주세요.");
  }
  await send(subscription, state);
}

/** 로그아웃할 때 부른다. 실패해도 로그아웃은 막지 않는다. */
export async function removeDevice(): Promise<void> {
  try {
    const subscription = await currentSubscription();
    if (!subscription) return;
    await subscription.unsubscribe(); // 서버에 알리지 못해도 이 기기에는 더 오지 않는다.
    await send(subscription, OFF);
  } catch {
    // 서버에 남은 기기는 다음 알림을 보낼 때 지워진다.
  }
}

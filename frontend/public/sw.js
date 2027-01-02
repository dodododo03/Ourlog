// 알림만 맡는다. 화면이나 일기를 저장해 두지 않는다.
self.addEventListener("push", (event) => {
  const { title = "Ourlog", body = "", url = "/" } = event.data?.json() ?? {};
  event.waitUntil(self.registration.showNotification(title, { body, icon: "/icon-192.png", data: { url } }));
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(self.clients.openWindow(event.notification.data.url));
});
